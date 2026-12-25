import { chromium } from "playwright-core";
import { createServer } from "node:net";
import { spawn } from "node:child_process";
import { existsSync } from "node:fs";
import { mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { createHash } from "node:crypto";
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
const temp = await mkdtemp(join(tmpdir(), "clinical-workspace-"));
const probe = createServer();
await new Promise(resolve => probe.listen(0, "127.0.0.1", resolve));
const port = probe.address().port;
await new Promise(resolve => probe.close(resolve));
const env = { ...process.env, GAME_PORT: String(port), GAME_DB_PATH: join(temp, "game.sqlite3"),
  LOCALAPPDATA: temp, PYTHON: process.env.GAME_TEST_PYTHON || process.env.PYTHON || "python",
  PYTHONDONTWRITEBYTECODE: "1" };
delete env.GAME_PULSE_INSTALL; delete env.GAME_PME_DIR;
const server = spawn(process.execPath, ["server.mjs"], {
  cwd: fileURLToPath(new URL("../../playable-slice/", import.meta.url)), env, stdio: ["ignore","pipe","pipe"]
});
let errors = "", browser;
server.stderr.on("data", data => { errors += data.toString(); });
try {
  await new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(Error("Server startup timed out: " + errors)), 15000);
    server.stdout.on("data", data => {
      if (data.toString().includes("preview:")) { clearTimeout(timer); resolve(); }
    });
    server.once("exit", code => { clearTimeout(timer); reject(Error("Server exited " + code + ": " + errors)); });
  });
  browser = await chromium.launch({executablePath: chrome, headless: true,
    args: process.platform === "linux" ? ["--no-sandbox"] : []});
  const page = await browser.newPage({ viewport: {width: 1280, height: 900} });
  page.setDefaultTimeout(20000);
  const pageErrors = [];
  const externalRequests=[];
  page.on("request",request=>{
    const url=new URL(request.url());
    if(!["data:","blob:"].includes(url.protocol)&&url.origin!=="http://127.0.0.1:"+port)externalRequests.push(url.origin);
  });
  page.on("pageerror", e => pageErrors.push(e.message));
  await page.goto("http://127.0.0.1:" + port + "/workspace/");
  await openCaseLibrary(page);
  await page.getByRole("button", {name:"Generate new clinical case"}).waitFor();
  await page.getByLabel("Filter clinical cases").fill("no-synthetic-case-matches-this");
  await page.getByRole("heading",{name:"No matching clinical cases"}).waitFor();
  assert.equal(await page.getByRole("button",{name:"Generate new clinical case"}).count(),0);
  await page.getByRole("button",{name:"Clear filter"}).click();
  await page.getByRole("button",{name:"Generate new clinical case"}).waitFor();
  if(process.env.GAME_PROOF_DIR){
    await page.screenshot({path:join(process.env.GAME_PROOF_DIR,"case-library-desktop.png"),fullPage:true});
    await page.screenshot({path:join(process.env.GAME_PROOF_DIR,"case-library-desktop-viewport.png")});
  }
  await page.setViewportSize({width:390,height:844});
  const mobileSize=await page.evaluate(()=>({width:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth}));
  assert.ok(mobileSize.scroll<=mobileSize.width+1,JSON.stringify(mobileSize));
  if(process.env.GAME_PROOF_DIR){
    await page.screenshot({path:join(process.env.GAME_PROOF_DIR,"case-library-mobile.png"),fullPage:true});
    await page.screenshot({path:join(process.env.GAME_PROOF_DIR,"case-library-mobile-viewport.png")});
  }
  await page.setViewportSize({width:1280,height:900});
  await page.getByRole("link",{name:"Published cases",exact:true}).click();
  assert.equal(new URL(page.url()).hash,"#library-published");

  const id = "clinical-" + createHash("sha256").update(JSON.stringify(["adult-acute-v3", 2])).digest("hex").slice(0,16);
  await openCaseLibrary(page);
  await page.getByRole("button", {name:"Play · Adult acute assessment · " + id.slice(-6)}).click();
  await page.getByRole("heading",{name:"Encounter",exact:true}).waitFor();
  assert.ok(!new URL(page.url()).hash.startsWith("#library-"));
  await page.getByRole("heading", {name:"Presenting patient"}).waitFor();
  await page.getByRole("button", {name:"Interview", exact:true}).click();
  await page.getByLabel("Question for the patient").fill("Have you had a cough?");
  await page.getByRole("button", {name:"Ask patient"}).click();
  await page.getByText("I've had a cough for about four days.").waitFor();
  await page.getByRole("button", {name:"Examinations", exact:true}).click();
  await page.getByRole("listitem").filter({hasText:"Respiratory examination"}).getByRole("button", {name:"Examine"}).click();
  await page.getByText("Focal inspiratory crackles at the right base.").waitFor();
  await page.getByRole("button", {name:"Investigations", exact:true}).click();
  const orderCard = page.getByRole("heading", {name:"Order investigations"}).locator("..");
  for (const label of ["Full blood count", "Chemistry panel", "Arterial blood gas", "Serum ferritin", "Chest radiograph report"]) {
    await orderCard.getByRole("listitem").filter({hasText:label}).getByRole("button", {name:"Order"}).click();
  }
  assert.equal(await page.getByText("Focal inspiratory crackles at the right base.").count(), 0);
  await page.getByRole("button", {name:"Advance 1 h"}).click();
  await page.getByRole("rowheader", {name:"Haemoglobin"}).waitFor();
  await page.getByText(/^Sample lab-[0-9a-f]{24} · authored-cbc\/2$/).waitFor();
  for (const name of ["Red cell count", "Haematocrit", "MCH", "MCHC", "Platelet count",
    "Sodium", "Creatinine", "Arterial pH", "PaCO₂", "PaO₂"]) {
    await page.getByRole("rowheader", {name, exact:true}).waitFor();
  }
  await page.getByText(/^Sample lab-[0-9a-f]{24} · authored-chemistry\/1$/).waitFor();
  await page.getByText(/^Sample lab-[0-9a-f]{24} · authored-abg\/1$/).waitFor();
  await page.getByText("Right lower-zone air-space opacity.").waitFor();
  const playUrl = page.url();
  await page.reload();
  await page.getByRole("heading", {name:"Presenting patient"}).waitFor();
  assert.equal(page.url(), playUrl);
  await page.getByRole("button", {name:"Reasoning", exact:true}).click();
  await page.getByLabel("Leading diagnosis").selectOption("pneumonia");
  await page.getByLabel("Concurrent diagnosis").selectOption("iron_deficiency_anemia");
  for (const name of ["Respiratory examination", "Full blood count", "Chemistry panel", "Arterial blood gas",
    "Serum ferritin", "Chest radiograph report"]) {
    await page.getByRole("checkbox", {name:new RegExp("Cite " + name)}).check();
  }
  await page.getByRole("textbox",{name:"Reasoning",exact:true}).fill("Acute focal respiratory findings with low haemoglobin and ferritin.");
  await page.getByRole("button", {name:"Review submission"}).click();
  await page.getByRole("heading", {name:"Review submission"}).waitFor();
  await page.getByRole("button", {name:"Confirm submission"}).click();
  await page.getByRole("heading", {name:"Case feedback"}).waitFor();
  await page.getByText("Community-acquired pneumonia and Iron deficiency anaemia").waitFor();
  await page.getByText(/^Cited observations \(\d+\)$/).click();
  const citedCbc = page.locator(".work-debrief-observation").filter({hasText:"Full blood count"});
  await citedCbc.locator("summary").click();
  await citedCbc.getByRole("rowheader", {name:"Haemoglobin"}).waitFor();
  await page.getByText(/^Uncited observations \(\d+\)$/).waitFor();
  await page.getByRole("button", {name:"Skip review"}).click();
  await page.getByRole("heading", {name:"Review the case"}).waitFor({state:"hidden"});
  await page.reload();
  await page.getByRole("button", {name:"Reasoning", exact:true}).click();
  await page.getByRole("heading", {name:"Case feedback"}).waitFor();
  const renalId = "clinical-" + createHash("sha256").update(JSON.stringify(["adult-acute-v3", 5])).digest("hex").slice(0,16);
  await openCaseLibrary(page);
  await page.getByRole("button", {name:"Play · Adult acute assessment · " + renalId.slice(-6)}).click();
  await page.getByRole("heading",{name:"Encounter",exact:true}).waitFor();
  assert.ok(!new URL(page.url()).hash.startsWith("#library-"));
  await page.getByText("Thirst and frequent urination", {exact:true}).waitFor();
  await page.getByRole("button", {name:"Interview", exact:true}).click();
  await page.getByLabel("Question for the patient").fill("Have you been thirsty and urinating more?");
  await page.getByRole("button", {name:"Ask patient"}).click();
  await page.getByText(/much thirstier than usual/).waitFor();
  await page.getByRole("button", {name:"Investigations", exact:true}).click();
  for (const label of ["12-lead ECG report", "Urinalysis", "Chemistry panel"]) {
    await page.getByRole("heading", {name:"Order investigations"}).locator("..")
      .getByRole("listitem").filter({hasText:label}).getByRole("button", {name:"Order"}).click();
  }
  await page.getByRole("button", {name:"Advance 1 h"}).click();
  await page.getByRole("rowheader", {name:"Specific gravity"}).waitFor();
  await page.getByText("2+", {exact:true}).waitFor();
  await page.getByRole("button", {name:"Inspect ECG waveform"}).click();
  await page.getByRole("heading", {name:"Released ECG waveform"}).waitFor();
  await page.getByLabel("Waveform channel").selectOption("7");
  await page.getByRole("img", {name:/V2, mV/}).waitFor();
  await page.getByRole("button", {name:"Close result"}).click();
  await page.reload();
  await page.getByRole("button", {name:"Investigations", exact:true}).click();
  await page.getByRole("button", {name:"Inspect ECG waveform"}).click();
  await page.getByRole("heading", {name:"Released ECG waveform"}).waitFor();
  console.log("Browser encounter: Generate new clinical case");
  await openCaseLibrary(page);
  await page.getByRole("button", {name:"Generate new clinical case"}).click();
  await page.getByRole("heading",{name:"Encounter",exact:true}).waitFor();
  assert.ok(!new URL(page.url()).hash.startsWith("#library-"));
  await page.getByRole("heading", {name:"Presenting patient"}).waitFor();
  assert.notEqual(page.url(), playUrl);
  const anaemiaId = "clinical-" + createHash("sha256").update(JSON.stringify(["adult-pathology-v4", 2])).digest("hex").slice(0,16);
  await openCaseLibrary(page);
  await page.getByRole("button", {name:"Play · Adult assessment · fatigue · " + anaemiaId.slice(-6)}).click();
  await page.getByRole("heading",{name:"Encounter",exact:true}).waitFor();
  assert.ok(!new URL(page.url()).hash.startsWith("#library-"));
  await page.getByText("Tiredness and reduced exercise tolerance", {exact:true}).waitFor();
  await page.getByRole("button", {name:"Interview", exact:true}).click();
  await page.getByLabel("Question for the patient").fill("Have you had joint pain or morning stiffness?");
  await page.getByRole("button", {name:"Ask patient"}).click();
  await page.getByText(/painful, stiff joints for several months/).waitFor();
  await page.getByRole("button", {name:"Investigations", exact:true}).click();
  for (const label of ["Full blood count", "Iron studies", "C-reactive protein", "Soluble transferrin receptor"]) {
    await page.getByRole("heading", {name:"Order investigations"}).locator("..")
      .getByRole("listitem").filter({hasText:label}).getByRole("button", {name:"Order"}).click();
  }
  await page.getByRole("button", {name:"Advance 1 h"}).click();
  await page.getByRole("rowheader", {name:"Transferrin saturation", exact:true}).waitFor();
  await page.getByRole("button", {name:"Advance 1 h"}).click();
  await page.getByRole("rowheader", {name:"Soluble transferrin receptor", exact:true}).waitFor();
  await page.getByRole("button", {name:"Reasoning", exact:true}).click();
  await page.getByLabel("Leading diagnosis").selectOption("iron_deficiency_anemia");
  await page.getByLabel("Concurrent diagnosis").selectOption("anemia_of_inflammation");
  for (const label of ["Patient report", "Full blood count", "Iron studies", "C-reactive protein", "Soluble transferrin receptor"]) {
    await page.getByRole("checkbox", {name:new RegExp("Cite " + label)}).check();
  }
  await page.getByRole("button", {name:"Review submission"}).click();
  await page.getByRole("button", {name:"Confirm submission"}).click();
  await page.getByRole("heading", {name:"Case feedback"}).waitFor();
  await page.getByText("Iron deficiency anaemia and Anaemia of inflammation").waitFor();
  await page.getByText("Diagnostic conclusion", {exact:true}).locator("xpath=following-sibling::dd[1]")
    .filter({hasText:/^Reference match$/}).waitFor();
  await page.getByText("Support from cited evidence", {exact:true}).locator("xpath=following-sibling::dd[1]")
    .filter({hasText:/^Supported$/}).waitFor();
  await page.getByRole("heading",{name:"Your submission"}).waitFor();
  await page.getByRole("heading",{name:"Review the recorded evidence"}).waitFor();
  const citedGroup=page.locator("details.work-debrief-group").filter({has:page.getByText(/^Cited observations/)});
  await citedGroup.locator(":scope > summary").click();
  const citedCBC=citedGroup.locator("details.work-debrief-observation").filter({has:page.getByText(/^Full blood count . /)});
  await citedCBC.locator(":scope > summary").click();
  await citedCBC.getByRole("rowheader",{name:"Haemoglobin",exact:true}).waitFor();
  console.log("Browser encounter: Generate anaemia assessment");
  await openCaseLibrary(page);
  await page.getByRole("button", {name:"Generate anaemia assessment"}).click();
  await page.getByRole("heading",{name:"Encounter",exact:true}).waitFor();
  assert.ok(!new URL(page.url()).hash.startsWith("#library-"));
  await page.getByRole("heading", {name:"Presenting patient"}).waitFor();
  const priorAnaemiaUrl = page.url();
  console.log("Browser encounter: Generate varied anaemia assessment");
  await openCaseLibrary(page);
  await page.getByRole("button", {name:"Generate varied anaemia assessment", exact:true}).click();
  await page.getByRole("heading",{name:"Encounter",exact:true}).waitFor();
  assert.ok(!new URL(page.url()).hash.startsWith("#library-"));
  await page.waitForURL(url => url.href !== priorAnaemiaUrl);
  await page.getByRole("heading", {name:"Presenting patient"}).waitFor();
  assert.notEqual(page.url(), priorAnaemiaUrl);
  const variedUrl = page.url();
  await page.getByRole("button", {name:"Investigations", exact:true}).click();
  for (const label of ["Full blood count", "Iron studies"]) {
    await page.getByRole("heading", {name:"Order investigations"}).locator("..")
      .getByRole("listitem").filter({hasText:label}).getByRole("button", {name:"Order"}).click();
  }
  await page.getByRole("button", {name:"Advance 1 h"}).click();
  await page.getByRole("rowheader", {name:"Transferrin saturation", exact:true}).waitFor();
  const priorSaturation = await page.getByRole("rowheader", {name:"Transferrin saturation", exact:true})
    .locator("..").innerText();
  await page.reload();
  await page.getByRole("button", {name:"Investigations", exact:true}).click();
  await page.getByRole("rowheader", {name:"Transferrin saturation", exact:true}).waitFor();
  assert.equal(page.url(), variedUrl);
  assert.equal(await page.getByRole("rowheader", {name:"Transferrin saturation", exact:true})
    .locator("..").innerText(), priorSaturation);
  const previousUrl = page.url();
  console.log("Browser encounter: Generate metabolic assessment");
  await openCaseLibrary(page);
  await page.getByRole("button", {name:"Generate metabolic assessment", exact:true}).click();
  await page.getByRole("heading",{name:"Encounter",exact:true}).waitFor();
  assert.ok(!new URL(page.url()).hash.startsWith("#library-"));
  await page.waitForURL(url => url.href !== previousUrl);
  await page.getByRole("heading", {name:"Presenting patient"}).waitFor();
  await page.getByRole("button", {name:"Investigations", exact:true}).click();
  for (const label of ["Chemistry panel", "Urinalysis"]) {
    await page.getByRole("heading", {name:"Order investigations"}).locator("..")
      .getByRole("listitem").filter({hasText:label}).getByRole("button", {name:"Order"}).click();
  }
  await page.getByRole("button", {name:"Advance 1 h"}).click();
  await page.getByRole("rowheader", {name:"Creatinine", exact:true}).waitFor();
  await page.getByRole("rowheader", {name:"Specific gravity", exact:true}).waitFor();
  await page.getByRole("button", {name:"Reasoning", exact:true}).click();
  await page.getByLabel("Leading diagnosis").selectOption("pneumonia");
  await page.getByRole("checkbox", {name:/Cite Chemistry panel/}).check();
  await page.getByRole("button", {name:"Review submission"}).click();
  await page.getByRole("button", {name:"Confirm submission"}).click();
  await page.getByRole("heading", {name:"Case feedback"}).waitFor();
  await page.getByText("evidence binding details", {exact:true}).click();
  await page.getByText(/Community-acquired pneumonia: no modeled evidence pathway/).waitFor();
  const metabolicUrl = page.url();
  await page.reload();
  await page.getByRole("button", {name:"Reasoning", exact:true}).click();
  await page.getByRole("heading", {name:"Case feedback"}).waitFor();
  assert.equal(page.url(), metabolicUrl);
  // Exercise the new mixed case and all three diagnosis slots, including
  // a real IndexedDB draft reload before submission.
  console.log("Browser encounter: Generate mixed-system assessment");
  await openCaseLibrary(page);
  await page.getByRole("button", {name:"Generate mixed-system assessment", exact:true}).click();
  await page.getByRole("heading",{name:"Encounter",exact:true}).waitFor();
  assert.ok(!new URL(page.url()).hash.startsWith("#library-"));
  await page.waitForURL(url => url.href !== metabolicUrl);
  await page.getByText("Tiredness with recent thirst", {exact:true}).waitFor();
  const mixedUrl = page.url();
  await page.getByRole("button", {name:"Investigations", exact:true}).click();
  for (const label of ["Full blood count", "Iron studies", "Chemistry panel"]) {
    await page.getByRole("heading", {name:"Order investigations"}).locator("..")
      .getByRole("listitem").filter({hasText:label}).getByRole("button", {name:"Order"}).click();
  }
  await page.getByRole("button", {name:"Advance 1 h"}).click();
  await page.getByRole("rowheader", {name:"Haemoglobin", exact:true}).waitFor();
  await page.getByRole("rowheader", {name:"Transferrin saturation", exact:true}).waitFor();
  await page.getByRole("rowheader", {name:"Creatinine", exact:true}).waitFor();
  await page.getByRole("button", {name:"Reasoning", exact:true}).click();
  await page.getByLabel("Leading diagnosis").selectOption("iron_deficiency_anemia");
  await page.getByLabel("Concurrent diagnosis").selectOption("anemia_of_inflammation");
  await page.getByLabel("Additional condition").selectOption("hyperglycemia");
  await page.getByRole("checkbox", {name:/Cite Full blood count/}).check();
  await page.getByText("Draft saved", {exact:true}).waitFor();
  await page.reload();
  await page.getByRole("button", {name:"Reasoning", exact:true}).click();
  await page.getByText("Draft saved", {exact:true}).waitFor();
  assert.equal(await page.getByLabel("Leading diagnosis").inputValue(), "iron_deficiency_anemia");
  assert.equal(await page.getByLabel("Concurrent diagnosis").inputValue(), "anemia_of_inflammation");
  assert.equal(await page.getByLabel("Additional condition").inputValue(), "hyperglycemia");
  await page.getByRole("button", {name:"Review submission"}).click();
  await page.getByRole("heading", {name:"Review submission"}).waitFor();
  assert.equal(await page.locator("dt").filter({hasText:/^Additional condition$/}).locator("xpath=following-sibling::dd[1]").innerText(), "Hyperglycaemia");
  await page.getByRole("button", {name:"Confirm submission"}).click();
  await page.getByRole("heading", {name:"Case feedback"}).waitFor();
  await page.getByText("evidence binding details", {exact:true}).click();
  await page.getByText(/Hyperglycaemia: elevated blood glucose/).waitFor();
  await page.reload();
  await page.getByRole("button", {name:"Reasoning", exact:true}).click();
  await page.getByRole("heading", {name:"Case feedback"}).waitFor();
  assert.equal(page.url(), mixedUrl);
  console.log("Browser encounter: Generate respiratory assessment");
  await openCaseLibrary(page);
  await page.getByRole("button", {name:"Generate respiratory assessment", exact:true}).click();
  await page.getByRole("heading",{name:"Encounter",exact:true}).waitFor();
  assert.ok(!new URL(page.url()).hash.startsWith("#library-"));
  await page.waitForURL(url => url.href !== mixedUrl);
  await page.getByText("Shortness of breath and cough", {exact:true}).waitFor();
  const respiratoryUrl = page.url();
  await page.getByRole("button", {name:"Interview", exact:true}).click();
  await page.getByLabel("Question for the patient").fill("Have you noticed wheezing?");
  await page.getByRole("button", {name:"Ask patient"}).click();
  await page.getByText(/wheezing sound in my chest|without a whistling sound/).waitFor();
  await page.getByRole("button", {name:"Investigations", exact:true}).click();
  for (const label of ["Arterial blood gas", "Chemistry panel", "C-reactive protein", "Chest radiograph report"]) {
    await page.getByRole("heading", {name:"Order investigations"}).locator("..")
      .getByRole("listitem").filter({hasText:label}).getByRole("button", {name:"Order"}).click();
  }
  await page.getByRole("button", {name:"Advance 1 h"}).click();
  await page.getByRole("rowheader", {name:"PaCO₂", exact:true}).waitFor();
  await page.getByRole("rowheader", {name:"Serum total CO₂", exact:true}).waitFor();
  await page.getByRole("rowheader", {name:"CRP", exact:true}).waitFor();
  await page.getByRole("button", {name:"Reasoning", exact:true}).click();
  await page.getByLabel("Leading diagnosis").selectOption("iron_deficiency_anemia");
  await page.getByRole("checkbox", {name:/Cite Arterial blood gas/}).check();
  await page.getByRole("button", {name:"Review submission"}).click();
  await page.getByRole("button", {name:"Confirm submission"}).click();
  await page.getByRole("heading", {name:"Case feedback"}).waitFor();
  await page.getByText("evidence binding details", {exact:true}).click();
  await page.getByText(/Iron deficiency anaemia: no modeled evidence pathway/).waitFor();
  await page.reload();
  await page.getByRole("button", {name:"Reasoning", exact:true}).click();
  await page.getByRole("heading", {name:"Case feedback"}).waitFor();
  assert.equal(page.url(), respiratoryUrl);
  console.log("Browser encounter: Generate acid-base assessment");
  await openCaseLibrary(page);
  await page.getByRole("button", {name:"Generate acid-base assessment", exact:true}).click();
  await page.getByRole("heading",{name:"Encounter",exact:true}).waitFor();
  assert.ok(!new URL(page.url()).hash.startsWith("#library-"));
  await page.waitForURL(url => url.href !== respiratoryUrl);
  await page.getByText("Tiredness and rapid breathing", {exact:true}).waitFor();
  const acidUrl = page.url();
  await page.getByRole("button", {name:"Investigations", exact:true}).click();
  const acidOrderCard = page.getByRole("heading", {name:"Order investigations"}).locator("..");
  assert.equal(await acidOrderCard.getByRole("listitem").filter({hasText:"Urinalysis"}).count(),0);
  for (const label of ["Arterial blood gas", "Chemistry panel", "Blood ketones (beta-hydroxybutyrate)", "Blood lactate"]) {
    await acidOrderCard.getByRole("listitem").filter({hasText:label}).getByRole("button", {name:"Order"}).click();
  }
  await page.getByRole("button", {name:"Advance 1 h"}).click();
  await page.getByRole("rowheader", {name:"Arterial pH", exact:true}).waitFor();
  await page.getByRole("rowheader", {name:"Anion gap", exact:true}).waitFor();
  await page.getByRole("rowheader", {name:"Albumin-adjusted anion gap", exact:true}).waitFor();
  await page.getByRole("rowheader", {name:"Beta-hydroxybutyrate", exact:true}).waitFor();
  await page.getByRole("rowheader", {name:"Lactate", exact:true}).waitFor();
  await page.getByText(/authored-acid-base-chemistry\/1/).waitFor();
  await page.getByRole("button", {name:"Reasoning", exact:true}).click();
  await page.getByLabel("Leading diagnosis").selectOption("metabolic_acidosis_unspecified");
  await page.getByRole("checkbox", {name:/Cite Arterial blood gas/}).check();
  await page.getByText("Draft saved", {exact:true}).waitFor();
  await page.reload();
  await page.getByRole("button", {name:"Reasoning", exact:true}).click();
  await page.getByText("Draft saved", {exact:true}).waitFor();
  assert.equal(await page.getByLabel("Leading diagnosis").inputValue(),"metabolic_acidosis_unspecified");
  await page.getByRole("button", {name:"Review submission"}).click();
  await page.getByRole("button", {name:"Confirm submission"}).click();
  await page.getByRole("heading", {name:"Case feedback"}).waitFor();
  await page.getByText("Diagnostic conclusion",{exact:true}).locator("xpath=following-sibling::dd[1]")
    .filter({hasText:/^Appropriate uncertainty$/}).waitFor();
  await page.reload();
  await page.getByRole("button", {name:"Reasoning", exact:true}).click();
  await page.getByRole("heading", {name:"Case feedback"}).waitFor();
  assert.equal(page.url(),acidUrl);
  console.log("Browser encounter: Start mixed-case practice");
  await openCaseLibrary(page);
  await page.getByRole("button", {name:"Start mixed-case practice", exact:true}).click();
  await page.getByRole("heading",{name:"Encounter",exact:true}).waitFor();
  assert.ok(!new URL(page.url()).hash.startsWith("#library-"));
  await page.waitForURL(url => url.href !== acidUrl);
  await page.getByRole("heading", {name:"Presenting patient"}).waitFor();
  await page.getByText("Mixed-case practice. The family is withheld until feedback; available tests remain model-specific.", {exact:true}).waitFor();
  await openCaseLibrary(page);
  await page.getByLabel("Filter clinical cases").fill("Mixed clinical practice");
  await page.getByRole("button", {name:/^Play .*Mixed clinical practice/}).waitFor();
  await page.getByRole("button",{name:"Clear filter"}).click();
  const practiceUrl=page.url();
  await page.getByRole("button", {name:"Reasoning", exact:true}).click();
  await page.getByLabel("Leading diagnosis").selectOption("ketotic_acidosis");
  await page.getByRole("button", {name:"Review submission"}).click();
  await page.getByRole("button", {name:"Confirm submission"}).click();
  await page.getByRole("heading", {name:"Case feedback"}).waitFor();
  await page.reload();
  await page.getByRole("button", {name:"Reasoning", exact:true}).click();
  await page.getByRole("heading", {name:"Case feedback"}).waitFor();
  assert.equal(page.url(),practiceUrl);
  console.log("Browser encounter: Start mixed practice with lab variation");
  await openCaseLibrary(page);
  await page.getByRole("button", {name:"Start mixed practice with lab variation", exact:true}).click();
  await page.getByRole("heading",{name:"Encounter",exact:true}).waitFor();
  assert.ok(!new URL(page.url()).hash.startsWith("#library-"));
  await page.waitForURL(url => url.href !== practiceUrl);
  const measuredUrl=page.url();
  await page.getByText("Laboratory variation is fictional and bounded; repeat results may differ.",{exact:true}).waitFor();
  await page.getByRole("button",{name:"Investigations",exact:true}).click();
  await page.getByRole("heading",{name:"Order investigations"}).locator("..")
    .getByRole("listitem").filter({hasText:"Full blood count"}).getByRole("button",{name:"Order"}).click();
  await page.getByRole("button",{name:"Advance 1 h"}).click();
  await page.getByText(/fictional-lab-variation\/1:cbc/).waitFor();
  await page.getByText(/not calibrated analyzer performance/).waitFor();
  await page.reload();
  await page.getByRole("button",{name:"Investigations",exact:true}).click();
  await page.getByText(/fictional-lab-variation\/1:cbc/).waitFor();
  assert.equal(page.url(),measuredUrl);
  await page.getByRole("heading",{name:"Order investigations"}).locator("..")
    .getByRole("listitem").filter({hasText:"Full blood count"}).getByRole("button",{name:"Order"}).click();
  await page.getByRole("button",{name:"Advance 1 h"}).click();
  const comparison=page.getByRole("heading",{name:"Compare released measurements"}).locator("..");
  await comparison.waitFor();
  await comparison.getByLabel("Measurement to compare").selectOption({label:"Haemoglobin (g/L)"});
  assert.equal(await comparison.getByRole("table").getByRole("row").count(),3);
  await comparison.getByRole("img").waitFor();
  const baselineSample=comparison.getByLabel("Baseline sample");
  const followupSample=comparison.getByLabel("Follow-up sample");
  const beforeId=await baselineSample.inputValue(),afterId=await followupSample.inputValue();
  assert.ok(beforeId&&afterId&&beforeId!==afterId);
  const sampleValue=(await baselineSample.locator("option").evaluateAll(options=>Object.fromEntries(options.filter(o=>o.value).map(o=>[o.value,Number(o.textContent.split(" · ")[1].split(" ")[0])]))));
  const difference=sampleValue[afterId]-sampleValue[beforeId];
  const expectedDelta=`${difference>0?"+":""}${Number(difference.toPrecision(6))} g/L`;
  assert.equal((await comparison.getByLabel("Observed absolute change").textContent()).trim(),expectedDelta);
  await baselineSample.selectOption(afterId);
  await followupSample.selectOption(beforeId);
  await comparison.getByText("The follow-up must be collected after the baseline.",{exact:true}).waitFor();
  await baselineSample.selectOption(beforeId);
  await followupSample.selectOption(afterId);
  await comparison.getByLabel("Observed absolute change").waitFor();
  await page.reload();
  await page.getByRole("button",{name:"Investigations",exact:true}).click();
  await page.getByRole("heading",{name:"Compare released measurements"}).waitFor();
  await comparison.getByLabel("Measurement to compare").selectOption({label:"Haemoglobin (g/L)"});
  assert.equal((await comparison.getByLabel("Observed absolute change").textContent()).trim(),expectedDelta);
  for(let i=0;i<4;i++)await page.getByRole("button",{name:"Advance 1 h"}).click();
  await page.getByRole("note",{name:"Model time boundary"}).waitFor();
  await page.getByRole("heading",{name:"Order investigations"}).locator("..").getByRole("listitem").filter({hasText:"Full blood count"}).getByRole("button",{name:"Order"}).click();
  await page.getByRole("button",{name:/Advance to next expected report/}).click();
  await comparison.getByRole("table").getByRole("row").nth(3).waitFor();
  await comparison.getByText(/Follow-up is at or beyond the six-hour authored model boundary/).waitFor();
  if(process.env.GAME_PROOF_DIR)await page.screenshot({path:join(process.env.GAME_PROOF_DIR,"sample-change-after-horizon.png"),fullPage:true});
  {
  await page.setViewportSize({width:320,height:844});
  const mobileSize=await page.evaluate(()=>({document:document.documentElement.scrollWidth,viewport:document.documentElement.clientWidth}));
  assert.ok(mobileSize.document<=mobileSize.viewport+1,JSON.stringify(mobileSize));
  const changeCard=comparison.getByRole("region",{name:"Observed sample change"});
  await changeCard.scrollIntoViewIfNeeded();
  const box=await changeCard.boundingBox();assert.ok(box&&box.x>=0&&box.x+box.width<=321,JSON.stringify(box));
  if(process.env.GAME_PROOF_DIR)await changeCard.screenshot({path:join(process.env.GAME_PROOF_DIR,"sample-change-mobile-320.png")});
  await page.setViewportSize({width:1280,height:900});
  }
  console.log("Browser encounter: Generate renal assessment");
  await openCaseLibrary(page);
  await page.getByRole("button",{name:"Generate renal assessment",exact:true}).click();
  await page.getByRole("heading",{name:"Encounter",exact:true}).waitFor();
  assert.ok(!new URL(page.url()).hash.startsWith("#library-"));
  await page.waitForURL(url=>url.href!==measuredUrl);
  const renalUrl=page.url();
  await page.getByText("Tiredness and feeling unwell",{exact:true}).waitFor();
  await page.getByRole("button",{name:"Investigations",exact:true}).click();
  const renalCard=page.getByRole("heading",{name:"Order investigations"}).locator("..");
  assert.equal(await renalCard.getByRole("listitem").filter({hasText:"Arterial blood gas"}).count(),0);
  assert.equal(await renalCard.getByRole("listitem").filter({hasText:"12-lead ECG report"}).count(),0);
  for (const label of ["Chemistry panel","Prior creatinine record","Urine sediment report"]) {
    await renalCard.getByRole("listitem").filter({hasText:label}).getByRole("button",{name:"Order"}).click();
  }
  await page.getByRole("button",{name:"Advance 1 h"}).click();
  await page.getByRole("rowheader",{name:"Creatinine",exact:true}).waitFor();
  await page.getByRole("rowheader",{name:"Granular casts",exact:true}).waitFor();
  const priorCard=page.getByRole("heading",{name:"Prior creatinine record",exact:true}).locator("..");
  await priorCard.getByText(/chart checked/).waitFor();
  await page.getByRole("button",{name:"Reasoning",exact:true}).click();
  await page.getByLabel("Leading diagnosis").selectOption("renal_dysfunction_unspecified");
  // Inspect the released observation and select it while using a filter.
  const citations=page.getByRole("region",{name:"Clinical evidence citation browser"});
  await citations.getByLabel("Evidence category").selectOption("investigation");
  await citations.getByLabel("Search recorded evidence").fill("creatinine");
  const reviewControl=citations.getByText("Review Chemistry panel observation",{exact:true});
  await reviewControl.focus(); await reviewControl.press("Enter");
  await citations.getByRole("rowheader",{name:"Creatinine",exact:true}).waitFor();
  const chemistryCheck=citations.getByRole("checkbox",{name:/Cite Chemistry panel/});
  await chemistryCheck.focus(); await chemistryCheck.press("Space");
  assert.equal(await chemistryCheck.isChecked(),true);
  await citations.getByText("Submission limit: 1 / 64 citations selected.",{exact:true}).waitFor();
  await citations.getByLabel("Search recorded evidence").fill("granular casts");
  assert.equal(await citations.getByRole("checkbox",{name:/Cite Chemistry panel/}).count(),0);
  await citations.getByText(/1 of \d+ recorded evidence items cited/).waitFor();
  await citations.getByRole("button",{name:"Clear evidence filter"}).click();
  assert.equal(await citations.getByRole("checkbox",{name:/Cite Chemistry panel/}).isChecked(),true);
  await citations.getByLabel("Evidence category").selectOption("cited");
  assert.equal(await citations.getByRole("checkbox").count(),1);
  await citations.getByLabel("Evidence category").selectOption("all");
  const citationLayout=await citations.locator(".work-citation-check").first().evaluate(label=>({
    box:label.querySelector("input").getBoundingClientRect().width,
    width:label.querySelector("span").getBoundingClientRect().width,
    height:label.querySelector("span").getBoundingClientRect().height}));
  assert.ok(citationLayout.box<=24&&citationLayout.width>=100&&citationLayout.height<=80,JSON.stringify(citationLayout));
  if(process.env.GAME_PROOF_DIR){
    await citations.getByText("Review Prior creatinine record observation",{exact:true}).click();
    await citations.getByText(/chart checked/).first().waitFor();
    await page.evaluate(()=>window.scrollTo(0,0));
    await page.screenshot({path:join(process.env.GAME_PROOF_DIR,"citation-browser-desktop.png"),fullPage:true});
    await page.screenshot({path:join(process.env.GAME_PROOF_DIR,"citation-browser-desktop-viewport.png")});
    await page.setViewportSize({width:390,height:844});
    const width=await page.evaluate(()=>({w:document.documentElement.clientWidth,s:document.documentElement.scrollWidth}));
    assert.ok(width.s<=width.w+1,JSON.stringify(width));
    const mobileNav=await page.locator(".work-sidebar").evaluate(el=>({height:el.getBoundingClientRect().height,buttons:[...el.querySelectorAll(".work-nav button")].map(b=>b.getBoundingClientRect().height)}));
    assert.ok(mobileNav.height<=280&&mobileNav.buttons.every(h=>h>=43),JSON.stringify(mobileNav));
    await page.evaluate(()=>window.scrollTo(0,0));
    await page.screenshot({path:join(process.env.GAME_PROOF_DIR,"citation-browser-mobile.png"),fullPage:true});
    await page.screenshot({path:join(process.env.GAME_PROOF_DIR,"citation-browser-mobile-viewport.png")});
    await page.setViewportSize({width:1280,height:900});
  }

  await page.getByRole("checkbox",{name:/Cite Chemistry panel/}).check();
  await page.getByRole("checkbox",{name:/Cite Prior creatinine record/}).check();
  await page.getByText("Draft saved",{exact:true}).waitFor();
  await page.reload();
  await page.getByRole("button",{name:"Reasoning",exact:true}).click();
  await page.getByText("Draft saved",{exact:true}).waitFor();
  assert.equal(await page.getByLabel("Leading diagnosis").inputValue(),"renal_dysfunction_unspecified");
  assert.equal(await page.getByRole("checkbox",{name:/Cite Prior creatinine record/}).isChecked(),true);
  await page.getByRole("button",{name:"Review submission"}).click();
  await page.getByText(/Chart checked/).waitFor();
  await page.getByRole("button",{name:"Confirm submission"}).click();
  await page.getByRole("heading",{name:"Case feedback"}).waitFor();
  await page.reload();
  await page.getByRole("button",{name:"Reasoning",exact:true}).click();
  await page.getByRole("heading",{name:"Case feedback"}).waitFor();
  assert.equal(page.url(),renalUrl);
  console.log("Browser encounter: Generate cardiac assessment");
  await openCaseLibrary(page);
  await page.getByRole("button",{name:"Generate cardiac assessment",exact:true}).click();
  await page.getByRole("heading",{name:"Encounter",exact:true}).waitFor();
  assert.ok(!new URL(page.url()).hash.startsWith("#library-"));
  await page.waitForURL(url=>url.href!==renalUrl);
  const cardiacUrl=page.url();
  await page.getByText("Exertional breathlessness and fatigue",{exact:true}).waitFor();
  await page.getByRole("button",{name:"Investigations",exact:true}).click();
  const cardiacCard=page.getByRole("heading",{name:"Order investigations"}).locator("..");
  assert.equal(await cardiacCard.getByRole("listitem").filter({hasText:"Chemistry panel"}).count(),0);
  for (const label of ["BNP","Written echocardiography measurements","Chest radiograph report"]) {
    await cardiacCard.getByRole("listitem").filter({hasText:label}).getByRole("button",{name:"Order"}).click();
  }
  await page.getByRole("button",{name:"Advance 1 h"}).click();
  await page.getByRole("rowheader",{name:"LV ejection fraction",exact:true}).waitFor();
  await page.getByText(/not an actual ultrasound or catheterization/).waitFor();
  await page.getByRole("button",{name:"Reasoning",exact:true}).click();
  await page.getByLabel("Leading diagnosis").selectOption("heart_failure");
  await page.getByRole("checkbox",{name:/Cite BNP/}).check();
  await page.getByRole("checkbox",{name:/Cite Written echocardiography measurements/}).check();
  await page.getByRole("button",{name:"Review submission"}).click();
  await page.getByRole("button",{name:"Confirm submission"}).click();
  await page.getByRole("heading",{name:"Case feedback"}).waitFor();
  await page.reload();
  await page.getByRole("button",{name:"Reasoning",exact:true}).click();
  await page.getByRole("heading",{name:"Case feedback"}).waitFor();
  assert.equal(page.url(),cardiacUrl);
  console.log("Browser encounter: Generate hepatobiliary assessment");
  await openCaseLibrary(page);
  await page.getByRole("button",{name:"Generate hepatobiliary assessment",exact:true}).click();
  await page.getByRole("heading",{name:"Encounter",exact:true}).waitFor();
  assert.ok(!new URL(page.url()).hash.startsWith("#library-"));
  await page.waitForURL(url=>url.href!==cardiacUrl);
  const hepaticUrl=page.url();
  await page.getByText("Fatigue and feeling generally unwell",{exact:true}).waitFor();
  await page.getByRole("button",{name:"Interview",exact:true}).click();
  await page.getByLabel("Question for the patient").fill("Have you had itching and dark urine and pale stools?");
  await page.getByRole("button",{name:"Ask patient"}).click();
  await page.getByText(/My skin has been itching more than usual|I haven't noticed new itching/).waitFor();
  await page.getByRole("button",{name:"Investigations",exact:true}).click();
  const hepaticCard=page.getByRole("heading",{name:"Order investigations"}).locator("..");
  assert.equal(await hepaticCard.getByRole("listitem").filter({hasText:"Full blood count"}).count(),0);
  for (const label of ["Liver enzymes","Bilirubin fractionation"]) {
    await hepaticCard.getByRole("listitem").filter({hasText:label}).getByRole("button",{name:"Order"}).click();
  }
  await page.getByRole("button",{name:"Advance 1 h"}).click();
  for(const label of ["ALT","Alkaline phosphatase","ALT/ALP R ratio","Total bilirubin","Direct bilirubin","Indirect bilirubin"])
    await page.getByRole("rowheader",{name:label,exact:true}).waitFor();
  await page.getByText(/authored-liver-enzymes\/1/).waitFor();
  await page.getByText(/authored-bilirubin-fractionation\/1/).waitFor();
  await page.getByRole("button",{name:"Reasoning",exact:true}).click();
  await page.getByLabel("Leading diagnosis").selectOption("liver_injury_unspecified");
  for(const label of ["Liver enzymes","Bilirubin fractionation"])
    await page.getByRole("checkbox",{name:new RegExp("Cite "+label)}).check();
  await page.getByText("Draft saved",{exact:true}).waitFor();
  await page.getByRole("button",{name:"Review submission"}).click();
  await page.getByRole("button",{name:"Confirm submission"}).click();
  await page.getByRole("heading",{name:"Case feedback"}).waitFor();
  await page.reload();
  await page.getByRole("button",{name:"Reasoning",exact:true}).click();
  await page.getByRole("heading",{name:"Case feedback"}).waitFor();
  assert.equal(page.url(),hepaticUrl);
  console.log("Browser encounter: Generate cardiorenal assessment");
  await openCaseLibrary(page);
  await page.getByRole("button",{name:"Generate cardiorenal assessment",exact:true}).click();
  await page.getByRole("heading",{name:"Encounter",exact:true}).waitFor();
  assert.ok(!new URL(page.url()).hash.startsWith("#library-"));
  await page.waitForURL(url=>url.href!==hepaticUrl);
  const cardiorenalUrl=page.url();
  await page.getByText("Exertional breathlessness and fatigue",{exact:true}).waitFor();
  await page.getByRole("button",{name:"Investigations",exact:true}).click();
  const coupledCard=page.getByRole("heading",{name:"Order investigations"}).locator("..");
  assert.equal(await coupledCard.getByRole("listitem").filter({hasText:"Chemistry panel"}).count(),0);
  for(const label of ["BNP","Written echocardiography measurements","Renal function panel","Prior creatinine record","Urine sediment report"])
    await coupledCard.getByRole("listitem").filter({hasText:label}).getByRole("button",{name:"Order"}).click();
  await page.getByRole("button",{name:"Advance 1 h"}).click();
  await page.getByRole("rowheader",{name:"LV ejection fraction",exact:true}).waitFor();
  await page.getByRole("rowheader",{name:"Creatinine",exact:true}).waitFor();
  await page.getByRole("rowheader",{name:"Granular casts",exact:true}).waitFor();
  await page.getByText(/^Sample lab-[0-9a-f]{24} . authored-renal-function\/1$/).waitFor();
  await page.getByRole("button",{name:"Reasoning",exact:true}).click();
  await page.getByLabel("Leading diagnosis").selectOption("heart_failure");
  await page.getByLabel("Concurrent diagnosis").selectOption("cardiac_associated_renal_impairment");
  for(const label of ["BNP","Written echocardiography measurements","Renal function panel","Urine sediment report"])
    await page.getByRole("checkbox",{name:new RegExp("Cite "+label)}).check();
  await page.getByText("Draft saved",{exact:true}).waitFor();
  await page.getByRole("button",{name:"Review submission"}).click();
  await page.getByRole("button",{name:"Confirm submission"}).click();
  await page.getByRole("heading",{name:"Case feedback"}).waitFor();
  await page.reload();
  await page.getByRole("button",{name:"Reasoning",exact:true}).click();
  await page.getByRole("heading",{name:"Case feedback"}).waitFor();
  assert.equal(page.url(),cardiorenalUrl);
  console.log("Browser encounter: Start expanded mixed-case practice");
  await openCaseLibrary(page);
  await page.getByRole("button",{name:"Start expanded mixed-case practice",exact:true}).click();
  await page.getByRole("heading",{name:"Encounter",exact:true}).waitFor();
  assert.ok(!new URL(page.url()).hash.startsWith("#library-"));
  await page.waitForURL(url=>url.href!==cardiorenalUrl);
  const expandedUrl=page.url();
  await page.getByText("Laboratory variation is fictional and bounded; repeat results may differ.",{exact:true}).waitFor();
  await openCaseLibrary(page);
  await page.getByLabel("Filter clinical cases").fill("Expanded mixed clinical practice");
  await page.getByRole("button",{name:/^Play .*Expanded mixed clinical practice/}).waitFor();
  await page.getByRole("button",{name:"Clear filter"}).click();
  await page.getByRole("button",{name:"Investigations",exact:true}).click();
  // Simulate a committed clock action followed by a malformed authoritative
  // readback. The UI must retain the original journal and recover exactly once.
  const bootPattern=/\/api\/bootstrap\?/;
  let invalidated=false;
  const invalidate=async route=>{
    const response=await route.fetch(), data=await response.json();
    if(!invalidated && data.projection?.data?.clinical){
      data.projection.data.clinical.evidence=null;
      invalidated=true;
    }
    await route.fulfill({response,json:data});
  };
  const timeLabel=page.locator(".work-clock strong");
  assert.equal(await timeLabel.innerText(),"0.0 s");
  await page.route(bootPattern,invalidate);
  await page.getByRole("button",{name:"Advance 5 min",exact:true}).click();
  await page.getByText("Response uncertain. Retry the same request before making another change.",{exact:true}).waitFor();
  await page.getByRole("button",{name:"Retry same request",exact:true}).waitFor();
  assert.ok(invalidated);
  assert.equal(await timeLabel.innerText(),"0.0 s");
  await page.unroute(bootPattern,invalidate);
  await page.getByRole("button",{name:"Retry same request",exact:true}).click();
  await page.locator(".work-clock strong").filter({hasText:/^5 min$/}).waitFor();
  await page.getByRole("button",{name:"Retry same request",exact:true}).waitFor({state:"hidden"});

  await page.getByRole("heading",{name:"Order investigations"}).locator("..")
    .getByRole("listitem").filter({hasText:"Full blood count"}).getByRole("button",{name:"Order"}).click();
  await page.getByRole("button",{name:"Advance 1 h"}).click();
  await page.getByText(/fictional-lab-variation\/1:cbc/).waitFor();
  await page.getByRole("button",{name:"Reasoning",exact:true}).click();
  await page.getByLabel("Leading diagnosis").selectOption("acute_tubular_injury");
  await page.getByRole("checkbox",{name:/Cite Full blood count/}).check();
  await page.getByText("Draft saved",{exact:true}).waitFor();
  await page.getByRole("button",{name:"Review submission"}).click();
  await page.getByRole("button",{name:"Confirm submission"}).click();
  await page.getByRole("heading",{name:"Case feedback"}).waitFor();
  await page.reload();
  await page.getByRole("button",{name:"Reasoning",exact:true}).click();
  await page.getByRole("heading",{name:"Case feedback"}).waitFor();
  assert.equal(page.url(),expandedUrl);
  console.log("Browser encounter: Start comprehensive mixed-case practice");
  await openCaseLibrary(page);
  await page.getByRole("button",{name:"Start comprehensive mixed-case practice",exact:true}).click();
  await page.getByRole("heading",{name:"Encounter",exact:true}).waitFor();
  assert.ok(!new URL(page.url()).hash.startsWith("#library-"));
  await page.waitForURL(url=>url.href!==expandedUrl);
  const comprehensiveUrl=page.url();
  await page.getByText("Laboratory variation is fictional and bounded; repeat results may differ.",{exact:true}).waitFor();
  await openCaseLibrary(page);
  await page.getByLabel("Filter clinical cases").fill("Comprehensive mixed clinical practice");
  await page.getByRole("button",{name:/^Play .*Comprehensive mixed clinical practice/}).waitFor();
  await page.getByRole("button",{name:"Clear filter"}).click();
  await page.getByRole("button",{name:"Investigations",exact:true}).click();
  const comprehensiveCard=page.getByRole("heading",{name:"Order investigations"}).locator("..");
  // Select an investigation from the actual public catalog, not hidden family truth.
  const possible=["Full blood count","BNP","Liver enzymes"];
  let selectedPanel="";
  for(const label of possible){
    const row=comprehensiveCard.getByRole("listitem").filter({hasText:label});
    if(await row.count()===1){
      await row.getByRole("button",{name:"Order"}).click();
      selectedPanel=label;break;
    }
  }
  assert.ok(selectedPanel);
  await page.getByRole("button",{name:"Advance 1 h"}).click();
  await page.getByText(/^Sample lab-[0-9a-f]{24} . fictional-lab-variation\/1:(cbc|bnp|liver_enzymes)$/).waitFor();
  await page.getByRole("button",{name:"Reasoning",exact:true}).click();
  await page.getByLabel("Leading diagnosis").selectOption("liver_injury_unspecified");
  await page.getByRole("checkbox",{name:new RegExp("Cite "+selectedPanel)}).check();
  await page.getByText("Draft saved",{exact:true}).waitFor();
  await page.getByRole("button",{name:"Review submission"}).click();
  await page.getByRole("button",{name:"Confirm submission"}).click();
  await page.getByRole("heading",{name:"Case feedback"}).waitFor();
  await page.reload();
  await page.getByRole("button",{name:"Reasoning",exact:true}).click();
  await page.getByRole("heading",{name:"Case feedback"}).waitFor();
  assert.equal(page.url(),comprehensiveUrl);
  console.log("Browser encounter: Generate sodium/water balance assessment");
  await openCaseLibrary(page);
  await page.getByRole("button",{name:"Generate sodium/water balance assessment",exact:true}).click();
  await page.getByRole("heading",{name:"Encounter",exact:true}).waitFor();
  assert.ok(!new URL(page.url()).hash.startsWith("#library-"));
  await page.waitForURL(url=>url.href!==comprehensiveUrl);
  const waterUrl=page.url();
  await page.getByText("Fatigue and feeling generally unwell",{exact:true}).waitFor();
  await page.getByRole("button",{name:"Interview",exact:true}).click();
  await page.getByLabel("Question for the patient").fill("Have you had a headache, nausea and diarrhoea?");
  await page.getByRole("button",{name:"Ask patient"}).click();
  await page.getByText(/I've had a dull headache|I haven't noticed a new headache/).waitFor();
  await page.getByRole("button",{name:"Investigations",exact:true}).click();
  const waterCard=page.getByRole("heading",{name:"Order investigations"}).locator("..");
  assert.equal(await waterCard.getByRole("listitem").filter({hasText:"Chemistry panel"}).count(),0);
  for(const label of ["Sodium and osmolality panel","Spot urine sodium and osmolality"])
    await waterCard.getByRole("listitem").filter({hasText:label}).getByRole("button",{name:"Order"}).click();
  await page.getByRole("button",{name:"Advance 1 h"}).click();
  for(const label of ["Sodium","Calculated effective osmolarity","Simulated measured serum osmolality","Urine osmolality","Urine sodium"])
    await page.getByRole("rowheader",{name:label,exact:true}).waitFor();
  await page.getByText(/^Sample lab-[0-9a-f]{24} . authored-sodium-osmolality\/1$/).waitFor();
  await page.getByRole("button",{name:"Reasoning",exact:true}).click();
  await page.getByLabel("Leading diagnosis").selectOption("hypotonic_sodium_imbalance_unspecified");
  for(const label of ["Sodium and osmolality panel","Spot urine sodium and osmolality"])
    await page.getByRole("checkbox",{name:new RegExp("Cite "+label)}).check();
  await page.getByText("Draft saved",{exact:true}).waitFor();
  await page.getByRole("button",{name:"Review submission"}).click();
  await page.getByRole("button",{name:"Confirm submission"}).click();
  await page.getByRole("heading",{name:"Case feedback"}).waitFor();
  await page.reload();
  await page.getByRole("button",{name:"Reasoning",exact:true}).click();
  await page.getByRole("heading",{name:"Case feedback"}).waitFor();
  assert.equal(page.url(),waterUrl);
  console.log("Browser encounter: Start ten-family mixed-case practice");
  await openCaseLibrary(page);
  await page.getByRole("button",{name:"Start ten-family mixed-case practice",exact:true}).click();
  await page.getByRole("heading",{name:"Encounter",exact:true}).waitFor();
  assert.ok(!new URL(page.url()).hash.startsWith("#library-"));
  await page.waitForURL(url=>url.href!==waterUrl);
  const tenFamilyUrl=page.url();
  await page.getByText("Laboratory variation is fictional and bounded; repeat results may differ.",{exact:true}).waitFor();
  await openCaseLibrary(page);
  await page.getByLabel("Filter clinical cases").fill("Ten-family mixed clinical practice");
  await page.getByRole("button",{name:/^Play .*Ten-family mixed clinical practice/}).waitFor();
  await page.getByRole("button",{name:"Clear filter"}).click();
  await page.getByRole("button",{name:"Investigations",exact:true}).click();
  const tenFamilyCard=page.getByRole("heading",{name:"Order investigations"}).locator("..");
  let selected5Panel="";
  for(const label of ["Full blood count","BNP","Liver enzymes","Sodium and osmolality panel"]){
    const row=tenFamilyCard.getByRole("listitem").filter({hasText:label});
    if(await row.count()===1){
      await row.getByRole("button",{name:"Order"}).click();
      selected5Panel=label;break;
    }
  }
  assert.ok(selected5Panel);
  await page.getByRole("button",{name:"Advance 1 h"}).click();
  await page.getByText(/^Sample lab-[0-9a-f]{24} . fictional-lab-variation\/1:(cbc|bnp|liver_enzymes|sodium_osmolality)$/).waitFor();
  await page.getByRole("button",{name:"Reasoning",exact:true}).click();
  await page.getByLabel("Leading diagnosis").selectOption("hypotonic_sodium_imbalance_unspecified");
  await page.getByRole("checkbox",{name:new RegExp("Cite "+selected5Panel)}).check();
  await page.getByText("Draft saved",{exact:true}).waitFor();
  await page.getByRole("button",{name:"Review submission"}).click();
  await page.getByRole("button",{name:"Confirm submission"}).click();
  await page.getByRole("heading",{name:"Case feedback"}).waitFor();
  await page.reload();
  await page.getByRole("button",{name:"Reasoning",exact:true}).click();
  await page.getByRole("heading",{name:"Case feedback"}).waitFor();
  assert.equal(page.url(),tenFamilyUrl);
  console.log("Browser encounter: Start clinical judgment practice");
  const priorJudgmentUrl=page.url();
  await openCaseLibrary(page);
  await page.getByRole("button",{name:"Start clinical judgment practice",exact:true}).click();
  await page.getByRole("heading",{name:"Encounter",exact:true}).waitFor();
  assert.ok(!new URL(page.url()).hash.startsWith("#library-"));
  await page.waitForURL(url=>url.href!==priorJudgmentUrl);
  const judgmentUrl=page.url();
  await page.getByText("Laboratory variation is fictional and bounded; repeat results may differ.",{exact:true}).waitFor();
  await page.getByRole("button",{name:"Reasoning",exact:true}).click();
  await page.getByLabel("Leading diagnosis").selectOption("pneumonia");
  await page.getByLabel("Concurrent diagnosis").selectOption("iron_deficiency_anemia");
  await page.getByLabel("Leading diagnosis").selectOption("unresolved_assessment");
  assert.equal(await page.getByLabel("Concurrent diagnosis").inputValue(),"");
  assert.equal(await page.getByLabel("Concurrent diagnosis").isDisabled(),true);
  assert.equal(await page.getByLabel("Alternative diagnosis").isDisabled(),true);
  await page.getByText("Draft saved",{exact:true}).waitFor();
  await page.getByRole("button",{name:"Review submission"}).click();
  await page.getByRole("button",{name:"Confirm submission"}).click();
  await page.getByRole("heading",{name:"Case feedback"}).waitFor();
  await page.getByText(/A deferred conclusion is not yet justified/).first().waitFor();
  await page.reload();
  await page.getByRole("button",{name:"Reasoning",exact:true}).click();
  await page.getByRole("heading",{name:"Case feedback"}).waitFor();
  assert.equal(page.url(),judgmentUrl);
  console.log("Browser encounter: Start shared-catalog practice");
  await openCaseLibrary(page);
  // Pin just this synthetic generation request to seed 15 (hepatobiliary).
  // The actual server handles the normal route, authority, persistence and reports.
  await page.evaluate(()=>{
    const original=crypto.randomUUID.bind(crypto);
    crypto.randomUUID=()=>{crypto.randomUUID=original;return "22f5859e-4ab1-4f90-b2bf-00000000000f";};
  });
  await page.getByRole("button",{name:"Start shared-catalog practice",exact:true}).click();
  await page.getByText(/the assessment menu is shared/).waitFor();
  const sharedUrl=page.url();
  await page.getByRole("button",{name:"Examinations",exact:true}).click();
  const sharedExamCard=page.getByRole("heading",{name:"Physical examination"}).locator("..");
  assert.equal(await sharedExamCard.getByRole("button",{name:"Examine",exact:true}).count(),5);
  await sharedExamCard.getByRole("listitem").filter({hasText:"Respiratory examination"}).getByRole("button",{name:"Examine"}).click();
  await page.getByRole("status").filter({hasText:/not modeled.*no result/i}).waitFor();
  await page.getByText("No examinations recorded.").waitFor();
  await sharedExamCard.getByRole("listitem").filter({hasText:"Abdominal examination"}).getByRole("button",{name:"Examine"}).click();
  await page.getByRole("heading",{name:"Recorded examinations"}).locator("..").getByText("Abdominal examination",{exact:true}).waitFor();
  await page.getByRole("button",{name:"Investigations",exact:true}).click();
  const sharedOrderCard=page.getByRole("heading",{name:"Order investigations"}).locator("..");
  assert.equal(await sharedOrderCard.getByRole("button",{name:"Order",exact:true}).count(),21);
  await sharedOrderCard.getByRole("listitem").filter({hasText:"Full blood count"}).getByRole("button",{name:"Order"}).click();
  await page.getByRole("status").filter({hasText:/not modeled.*no result/i}).waitFor();
  await page.getByText("No orders.",{exact:true}).waitFor();
  await page.getByText("No reports have been released.",{exact:true}).waitFor();
  await sharedOrderCard.getByRole("listitem").filter({hasText:"Liver enzymes"}).getByRole("button",{name:"Order"}).click();
  await page.getByRole("heading",{name:"Investigation orders"}).locator("..").getByText("Liver enzymes",{exact:true}).waitFor();
  await page.getByRole("button",{name:"Advance 1 h"}).click();
  await page.getByRole("rowheader",{name:"ALT",exact:true}).waitFor();
  if(process.env.GAME_PROOF_DIR) await page.screenshot({path:join(process.env.GAME_PROOF_DIR,"shared-catalog-investigations.png"),fullPage:true});
  await page.reload();
  await page.getByRole("button",{name:"Investigations",exact:true}).click();
  assert.equal(await sharedOrderCard.getByRole("button",{name:"Order",exact:true}).count(),21);
  await page.getByRole("rowheader",{name:"ALT",exact:true}).waitFor();
  await page.getByRole("button",{name:"Reasoning",exact:true}).click();
  await page.getByLabel("Leading diagnosis").selectOption("unresolved_assessment");
  await page.getByText("Draft saved",{exact:true}).waitFor();
  await page.getByRole("button",{name:"Review submission"}).click();
  await page.getByRole("button",{name:"Confirm submission"}).click();
  await page.getByRole("heading",{name:"Case feedback"}).waitFor();
  await page.reload();
  await page.getByRole("button",{name:"Reasoning",exact:true}).click();
  await page.getByRole("heading",{name:"Case feedback"}).waitFor();
  assert.equal(page.url(),sharedUrl);
  console.log("Browser encounter: Generate adrenal-axis assessment");
  await openCaseLibrary(page);
  await page.getByRole("button",{name:"Generate adrenal-axis assessment",exact:true}).click();
  await page.waitForURL(url=>url.href!==sharedUrl);
  await page.getByRole("heading",{name:"Presenting patient"}).waitFor();
  const adrenalUrl=page.url();
  await page.getByRole("button",{name:"Interview",exact:true}).click();
  await page.getByLabel("Question for the patient").fill("Have you had nausea, confusion, weight loss, skin darkening and salt cravings?");
  await page.getByRole("button",{name:"Ask patient"}).click();
  await page.getByText(/I've felt nauseated at times|I haven't noticed much nausea/).waitFor();
  const scopedHistory=page.getByRole("region",{name:"Interview history",exact:true});
  await page.getByLabel("Question for the patient").fill("Has your mother had nausea and confusion?");
  await page.getByRole("button",{name:"Ask patient"}).click();
  await scopedHistory.getByRole("listitem").last().getByText("I'm not sure about that.",{exact:true}).waitFor();
  await page.getByLabel("Question for the patient").fill("Has your mother had confusion and have you yourself had nausea?");
  await page.getByRole("button",{name:"Ask patient"}).click();
  await scopedHistory.getByRole("listitem").last().getByText(/(?:I've felt nauseated at times|I haven't noticed much nausea).*I'm not sure about that\./s).waitFor();
  await scopedHistory.getByRole("listitem").last().getByText(/Has your mother had confusion and have you yourself had nausea/).waitFor();
  await page.getByRole("button",{name:"Examinations",exact:true}).click();
  const adrenalExamCard=page.getByRole("heading",{name:"Physical examination"}).locator("..");
  assert.equal(await adrenalExamCard.getByRole("button",{name:"Examine",exact:true}).count(),2);
  await adrenalExamCard.getByRole("listitem").filter({hasText:"General appearance"}).getByRole("button",{name:"Examine"}).click();
  await page.getByRole("button",{name:"Investigations",exact:true}).click();
  const adrenalOrderCard=page.getByRole("heading",{name:"Order investigations"}).locator("..");
  assert.equal(await adrenalOrderCard.getByRole("button",{name:"Order",exact:true}).count(),3);
  for(const name of ["Sodium and osmolality panel","Spot urine sodium and osmolality","Basal cortisol and ACTH"])
    await adrenalOrderCard.getByRole("listitem").filter({hasText:name}).getByRole("button",{name:"Order"}).click();
  await page.getByRole("button",{name:"Advance 5 min",exact:true}).click();
  await page.getByText("No reports have been released.",{exact:true}).waitFor();
  await page.getByRole("button",{name:"Advance 1 h"}).click();
  for(const name of ["Sodium","Urine sodium","Cortisol","ACTH"])
    await page.getByRole("rowheader",{name,exact:true}).waitFor();
  await page.getByText(/^Sample lab-[0-9a-f]{24} . authored-basal-adrenal-markers\/1$/).waitFor();
  if(process.env.GAME_PROOF_DIR) await page.screenshot({path:join(process.env.GAME_PROOF_DIR,"adrenal-investigations.png"),fullPage:true});
  await page.getByRole("button",{name:"Reasoning",exact:true}).click();
  await page.getByLabel("Leading diagnosis").selectOption("adrenal_axis_marker_unspecified");
  await page.getByRole("checkbox",{name:/Cite Basal cortisol and ACTH/}).check();
  await page.getByRole("button",{name:"Review submission"}).click();
  await page.getByRole("button",{name:"Confirm submission"}).click();
  await page.getByRole("heading",{name:"Case feedback"}).waitFor();
  await page.getByText(/No ACTH stimulation, measured aldosterone/).waitFor();
  await page.reload();
  await page.getByRole("button",{name:"Reasoning",exact:true}).click();
  await page.getByRole("heading",{name:"Case feedback"}).waitFor();
  assert.equal(page.url(),adrenalUrl);
  console.log("Browser view: Learning progress");
  await page.getByRole("button",{name:"Learning progress",exact:true}).click();
  await page.getByRole("heading",{name:"Completed fictional assessments"}).waitFor();
  await page.getByRole("heading",{name:"Reference accuracy"}).waitFor();
  await page.getByRole("heading",{name:"Cited evidence"}).waitFor();
  await page.getByRole("heading",{name:"Investigation coverage"}).waitFor();
  await page.getByRole("heading",{name:"By case family"}).waitFor();
  await page.getByRole("heading",{name:"By practice format"}).waitFor();
  assert.equal(await page.getByRole("columnheader",{name:"Evidence supported / assessed"}).count(),2);
  assert.equal(await page.getByRole("columnheader",{name:"Core tests released / assessed"}).count(),2);
  const refreshResponse=page.waitForResponse(response=>new URL(response.url()).pathname==="/api/bootstrap"&&response.request().method()==="GET");
  await page.getByRole("button",{name:"Refresh summary"}).click();
  assert.ok((await refreshResponse).ok());
  await page.getByRole("button",{name:"Refresh summary"}).and(page.locator("button:not(:disabled)")).waitFor();
  await page.getByText(/Only validated completed clinical encounters are scored/).waitFor();
  assert.equal(await page.getByRole("heading",{name:"Learning summary unavailable"}).count(),0);
  // Entire page remains usable on a phone; wide data tables scroll locally.
  await page.getByRole("heading",{name:"By practice format"}).waitFor();
  if(process.env.GAME_PROOF_DIR){
    await page.screenshot({path:join(process.env.GAME_PROOF_DIR,"learning-progress-desktop.png"),fullPage:true});
    await page.screenshot({path:join(process.env.GAME_PROOF_DIR,"learning-progress-desktop-viewport.png")});
  }
  await page.setViewportSize({width:390,height:844});
  await page.getByRole("heading",{name:"Completed fictional assessments"}).waitFor();
  const dimensions=await page.evaluate(()=>({width:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth}));
  assert.ok(dimensions.scroll<=dimensions.width+1,JSON.stringify(dimensions));
  await page.getByRole("heading",{name:"By practice format"}).scrollIntoViewIfNeeded();
  if(process.env.GAME_PROOF_DIR){
    await page.screenshot({path:join(process.env.GAME_PROOF_DIR,"learning-progress-mobile.png"),fullPage:true});
    await page.evaluate(()=>window.scrollTo(0,0));
    await page.screenshot({path:join(process.env.GAME_PROOF_DIR,"learning-progress-mobile-viewport.png")});
  }
  await page.setViewportSize({width:1280,height:900});
  assert.deepEqual(externalRequests, []);
  await openCaseLibrary(page);
  await page.getByRole("heading",{name:"Saved encounters",exact:true}).waitFor();
  await page.getByLabel("Filter saved encounters by status",{exact:true}).selectOption("encounter_complete");
  const completedButtons=page.getByRole("button",{name:/^Open encounter .*encounter_complete/});
  assert.ok(await completedButtons.count()>0);
  assert.equal(await page.getByRole("button",{name:/^Open encounter .*active,/}).count(),0);
  await completedButtons.first().click();
  await page.getByRole("button",{name:"Reasoning",exact:true}).click();
  await page.getByRole("heading",{name:"Case feedback"}).waitFor();
  assert.deepEqual(pageErrors, []);
  console.log("Browser encounter: Patient and contact history separation");
  await openCaseLibrary(page);
  await page.getByLabel("Filter clinical cases").fill(id);
  await page.getByRole("button", {name:"Play · Adult acute assessment · " + id.slice(-6)}).click();
  await page.getByRole("heading",{name:"Presenting patient"}).waitFor();
  const contactPlayUrl=page.url();
  await page.getByRole("button",{name:"Interview",exact:true}).click();
  await page.getByLabel("Question for the patient").fill("Does your roommate have fever?");
  await page.getByRole("button",{name:"Ask patient"}).click();
  await page.getByText("I'm not sure about that.",{exact:true}).waitFor();
  await page.getByLabel("Question for the patient").fill("Have you been around anyone with a cough?");
  await page.getByRole("button",{name:"Ask patient"}).click();
  await page.getByText("I haven't travelled recently and don't know of anyone sick around me.",{exact:true}).waitFor();
  await page.getByLabel("Question for the patient").fill("Have you had a cough and has your roommate had fever?");
  await page.getByRole("button",{name:"Ask patient"}).click();
  await page.getByText(/I've had a cough for about four days\. I'm not sure about that\./).waitFor();
  await page.reload();await page.getByRole("button",{name:"Interview",exact:true}).click();
  await page.getByText(/I've had a cough for about four days\. I'm not sure about that\./).waitFor();
  assert.equal(page.url(),contactPlayUrl);assert.deepEqual(pageErrors,[]);assert.deepEqual(externalRequests,[]);
  console.log("Clinical browser workflow passed.");
} finally {
  if (browser) await browser.close();
  // Windows can retain SQLite locks while the server/worker finishes.
  // Wait for this own child process before removing the exact disposable directory.
  if(server.exitCode===null&&server.signalCode===null){
    const closed=new Promise(resolve=>server.once("close",resolve));
    server.kill(); await closed;
  }
  await rm(temp, {recursive:true, force:true,maxRetries:5,retryDelay:200});
}
