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
      if(!baseline&&width<=390){
        const navLayout=await page.getByRole("navigation",{name:"Workspace sections"}).evaluate(el=>({height:el.getBoundingClientRect().height,buttons:[...el.querySelectorAll("button")].map(b=>({width:b.getBoundingClientRect().width,height:b.getBoundingClientRect().height,iconVisible:!!b.querySelector(".work-nav-icon svg")?.getBoundingClientRect().width,label:b.getAttribute("aria-label")}))}));
        assert.ok(navLayout.height<=112,"Mobile navigation fits in two compact rows, not a tall menu: "+JSON.stringify(navLayout));
        assert.equal(navLayout.buttons.length,9);
        assert.ok(navLayout.buttons.every(b=>b.height>=44&&b.width>=44&&b.iconVisible&&b.label),"All mobile destinations remain usable with labels and icons");
      }
      if(!baseline&&name==="01-library"){
        const start=page.getByRole("button",{name:"Start recommended practice",exact:true});
        const box=await start.boundingBox();
        assert.ok(box&&box.y>=0&&box.y+box.height<=(width===1440?900:844),"Recommended launch is visible without scrolling at "+width);
        assert.ok(await start.isEnabled());
      }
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
  if(!baseline) {
    await page.locator(".work-game-hero img").waitFor();
    assert.equal(await page.locator(".work-nav-icon svg").count(),9,"Every navigation destination has a meaningful icon");
    assert.equal(await page.locator(".work-game-hero img").getAttribute("aria-hidden"),"true","Decorative scene is not evidence");
    await page.waitForFunction(()=>{const el=document.querySelector(".work-game-hero img");return el?.complete&&el.naturalWidth===1200;});
    const artworkUrl=await page.locator(".work-game-hero img").getAttribute("src");
    const artworkResponse=await page.request.get(artworkUrl);
    assert.equal(artworkResponse.status(),200);
    assert.equal(artworkResponse.headers()["content-type"],"image/webp");
    assert.equal((await page.request.get("http://127.0.0.1:"+port+"/workspace/assets/arbitrary.webp")).status(),404);
  }
  if(!baseline){
    const hero=page.getByRole("region",{name:"Diagnostic practice introduction"});
    await hero.getByText(/Thirteen-family shared practice/i).waitFor();
    await page.getByLabel("Filter clinical cases").fill("no-synthetic-case-matches-this");
    assert.equal(await hero.getByRole("button",{name:"Start recommended practice",exact:true}).count(),0,"Quick launch must respect the current filter");
    await page.getByRole("button",{name:"Clear filter",exact:true}).click();
    await hero.getByRole("button",{name:"Start recommended practice",exact:true}).waitFor();
  }
  await capture("01-library");
  await page.evaluate(()=>{const original=crypto.randomUUID.bind(crypto);crypto.randomUUID=()=>{crypto.randomUUID=original;return "22f5859e-4ab1-4f90-b2bf-00000000000e";};});
  await page.getByRole("button",{name:baseline?"Start thirteen-family shared practice":"Start recommended practice",exact:true}).click();
  await page.getByRole("heading",{name:"Presenting patient"}).waitFor();
  if(!baseline) {
    const ward=page.getByRole("region",{name:"Assessment stations"});
    await ward.locator("img").waitFor();
    assert.equal(await ward.getByRole("button").count(),4);
    const geometry=()=>ward.evaluate(el=>{
      const art=el.querySelector("img").getBoundingClientRect();
      const buttons=[...el.querySelectorAll("button")].map(b=>b.getBoundingClientRect());
      const intersects=(a,b)=>a.left<b.right&&a.right>b.left&&a.top<b.bottom&&a.bottom>b.top;
      return {within:buttons.every(b=>b.left>=art.left&&b.right<=art.right&&b.top>=art.top&&b.bottom<=art.bottom),
        below:buttons.every(b=>b.top>=art.bottom),disjoint:buttons.every((a,i)=>buttons.slice(i+1).every(b=>!intersects(a,b)))};
    });
    assert.deepEqual(await geometry(),{within:true,below:false,disjoint:true},"Desktop stations are distinct hotspots within the room art");
    for(const [label,section] of [["Interview","Patient interview"],["Examine","Examinations"],["Investigate","Investigations"],["Prepare diagnosis","Reasoning"]]){
      await ward.getByRole("button",{name:label,exact:true}).click();
      await page.getByRole("heading",{level:1,name:section,exact:true}).waitFor();
      await nav("Encounter");
    }
    await page.setViewportSize({width:320,height:844});
    await ward.locator("img").waitFor();
    assert.deepEqual(await geometry(),{within:false,below:true,disjoint:true},"Narrow screens have distinct touch controls beneath the art");
    await page.getByRole("link",{name:"Open assessment stations"}).click();
    assert.equal(await page.evaluate(()=>location.hash),"#assessment-stations");
    if(out) await page.screenshot({path:join(out,"02-mobile-ward-map-320.png")});
    await ward.getByRole("button",{name:"Interview",exact:true}).click();
    await page.getByRole("heading",{level:1,name:"Patient interview",exact:true}).waitFor();
    await nav("Encounter");
    await page.setViewportSize({width:1440,height:900});
  }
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
  if(!baseline){
    const pin=page.getByRole("region",{name:"Interview history"}).getByRole("button",{name:/^Cite Patient report/});
    await pin.click();await page.getByRole("region",{name:"Interview history"}).getByRole("button",{name:/^Cite Patient report/,pressed:true}).waitFor();
  }
  await capture("03b-interview-history");
  const layout=await page.locator(".work-interview-layout").evaluate(el=>{
    const a=el.querySelector(".work-interview-composer").getBoundingClientRect();
    const b=el.querySelector(".work-transcript").getBoundingClientRect();
    return {a:a.right,b:b.left};
  });
  assert.ok(layout.a<=layout.b,"desktop transcript must sit beside composer");
  await page.setViewportSize({width:390,height:844});
  await page.getByRole("link",{name:"Read latest response"}).click();
  assert.equal(await page.evaluate(()=>location.hash),"#latest-patient-answer");
  if(out) await page.screenshot({path:join(out,"03c-mobile-latest-response.png")});
  await page.setViewportSize({width:1440,height:900});
  await nav("Examinations");
  await capture("04-examinations");
  await nav("Investigations");
  if(!baseline){
    const advance=page.getByRole("group",{name:"Advance clinical time"});
    await advance.waitFor();
    assert.ok(await advance.evaluate(el=>el.getBoundingClientRect().top<document.querySelector(".work-investigation-catalog").getBoundingClientRect().top));
  }
  if(!baseline) await page.getByRole("region",{name:"Investigation dispatch board"}).getByText("0 awaiting report",{exact:true}).waitFor();
  if(!baseline){
    const lab=page.getByRole("region",{name:"Investigation dispatch board"}).locator("img");
    await lab.waitFor();
    await page.waitForFunction(()=>document.querySelector(".work-dispatch img")?.naturalWidth===1200);
    assert.match(await lab.getAttribute("src"),/ward-lab-[A-Za-z0-9_-]+\.webp$/);
    assert.equal((await page.request.get(await lab.getAttribute("src"))).headers()["content-type"],"image/webp");
    assert.equal(await lab.getAttribute("aria-hidden"),"true");
  }
  await capture("05-investigations");
  await page.getByLabel("Search investigations").fill("CBC");
  await page.getByRole("heading",{name:"Order investigations"}).locator("..").getByRole("button",{name:"Order",exact:true}).click();
  if(!baseline) {
    const context=page.getByRole("region",{name:"Current patient context"});
    await context.getByText("1 pending investigation",{exact:true}).waitFor();
    await page.getByRole("region",{name:"Investigation dispatch board"}).getByText("1 awaiting report",{exact:true}).waitFor();
  }
  await page.getByRole("button",{name:/Advance to next expected report/}).click();
  await page.getByText(/fictional-lab-variation\/1:cbc/).waitFor();
  if(!baseline) await page.getByRole("region",{name:"Current patient context"}).getByText("0 pending investigations",{exact:true}).waitFor();
  if(!baseline) await page.getByRole("region",{name:"Investigation dispatch board"}).getByText("1 released",{exact:true}).waitFor();
  await page.getByRole("button",{name:"View released reports",exact:true}).click();
  if(!baseline){
    const plots=page.locator(".work-reference-plots");
    await plots.getByText(/Visualize recorded reference intervals/).click();
    const graph=page.getByRole("region",{name:"Plotted reference intervals"});
    await graph.getByText("Haemoglobin",{exact:true}).waitFor();
    const graphics=graph.locator("svg");
    assert.ok(await graphics.count()>=5,"CBC contains multiple bounded reported intervals");
    assert.ok(await graphics.evaluateAll(nodes=>nodes.every(svg=>{const band=svg.querySelectorAll("rect")[1];return band?.getAttribute("x")==="30"&&band?.getAttribute("width")==="40";})),"All recorded reference bands remain fixed on their interval-relative tracks");
    assert.equal(await graph.getByText(/normal|abnormal/i).count(),1,"Only the explanatory limitation mentions normal classification");
    if(out) await graph.screenshot({path:join(out,"06-visual-reference-intervals.png")});
    await page.setViewportSize({width:320,height:844});
    await graph.scrollIntoViewIfNeeded();
    const overflow=await page.evaluate(()=>{
      const width=document.documentElement.clientWidth,scroll=document.documentElement.scrollWidth;
      const offenders=Array.from(document.querySelectorAll("main *")).filter(el=>{
        const r=el.getBoundingClientRect();return r.width>0&&r.right+window.scrollX>width+1&&!el.closest(".work-lab-table-scroll");
      }).slice(0,12).map(el=>({tag:el.tagName,cls:typeof el.className==="string"?el.className:"svg",width:el.getBoundingClientRect().width,right:el.getBoundingClientRect().right+window.scrollX}));
      return {width,scroll,offenders};
    });
    assert.ok(overflow.scroll<=overflow.width+1,"Open reference plots fit a 320px viewport: "+JSON.stringify(overflow));
    if(out) await graph.screenshot({path:join(out,"06-visual-reference-intervals-320.png")});
    await page.setViewportSize({width:1440,height:900});
  }
  if(!baseline){
    const reports=page.getByRole("heading",{name:"Released reports"}).locator("..");
    const pin=reports.getByRole("button",{name:/^Cite Full blood count/});
    await pin.click();await reports.getByRole("button",{name:/^Cite Full blood count/,pressed:true}).waitFor();
  }
  if(out) await page.screenshot({path:join(out,"06-released-report.png")});
  if(!baseline){
    await nav("Encounter");
    const timeline=page.getByRole("list",{name:"Recorded encounter events"});
    await timeline.getByText("Report released",{exact:true}).waitFor();
    assert.deepEqual(await timeline.locator("li[data-event-kind]").evaluateAll(nodes=>nodes.map(el=>el.getAttribute("data-event-kind"))),["release","collection","order","interview"]);
    assert.equal(await timeline.locator(".work-timeline-icon svg").count(),4);
    if(out) await timeline.screenshot({path:join(out,"06-encounter-journey.png")});
  }
  await nav("Reasoning");
  if(!baseline){
    const desk=page.getByRole("region",{name:"Reasoning desk"}).locator("img");
    await desk.waitFor();
    await page.waitForFunction(()=>document.querySelector(".work-desk-banner img")?.naturalWidth===1200);
    assert.match(await desk.getAttribute("src"),/ward-desk-[A-Za-z0-9_-]+\.webp$/);
    assert.equal((await page.request.get(await desk.getAttribute("src"))).headers()["content-type"],"image/webp");
    assert.equal(await desk.getAttribute("aria-hidden"),"true");
  }
  let pinnedLabId="",pinnedHistoryId="";
  if(!baseline){
    const tray=page.getByRole("region",{name:"Pinned evidence"});
    const inventory=page.getByRole("region",{name:"Evidence inventory"});
    const history=inventory.locator('[data-evidence-kind="interview"]');
    const lab=inventory.locator('[data-evidence-kind="investigation"]');
    await history.getByText("1 cited",{exact:true}).waitFor();await lab.getByText("1 cited",{exact:true}).waitFor();
    const historyCard=tray.locator('[data-pin-kind="interview"]'),labCard=tray.locator('[data-pin-kind="investigation"]');
    await historyCard.waitFor();await labCard.waitFor();
    pinnedHistoryId=await historyCard.getAttribute("data-evidence-id");pinnedLabId=await labCard.getAttribute("data-evidence-id");
    assert.ok(pinnedHistoryId&&pinnedLabId&&pinnedHistoryId!==pinnedLabId);
    assert.equal(await tray.locator(".work-pin-card").count(),2);
    await historyCard.getByText("Recorded excerpt",{exact:true}).waitFor();
    await labCard.getByText("Haemoglobin",{exact:true}).waitFor();
    const previewHb=await labCard.locator(".work-pin-excerpt dl > div").filter({hasText:"Haemoglobin"}).locator("dd").textContent();
    await page.waitForFunction(()=>document.querySelector(".work-draft-state")?.textContent?.includes("Draft saved"));
    await page.reload();await nav("Reasoning");
    await tray.locator(".work-pin-card").nth(1).waitFor();
    assert.deepEqual(await tray.locator(".work-pin-card").evaluateAll(nodes=>nodes.map(el=>el.getAttribute("data-evidence-id"))),[pinnedHistoryId,pinnedLabId]);
    const dialog=page.getByRole("dialog",{name:"Pinned source observation"});
    const openHistory=historyCard.getByRole("button",{name:/^Open source/});
    await openHistory.click();await dialog.waitFor();
    await dialog.getByText("What symptoms have you been experiencing?",{exact:true}).waitFor();
    assert.ok((await dialog.textContent()).includes(pinnedHistoryId));
    await page.keyboard.press("Escape");await dialog.waitFor({state:"hidden"});
    await page.waitForFunction(label=>document.activeElement?.getAttribute("aria-label")===label,await openHistory.getAttribute("aria-label"));
    await page.setViewportSize({width:320,height:844});
    await page.getByRole("link",{name:"Jump to pinned evidence"}).click();
    assert.equal(await page.evaluate(()=>location.hash),"#pinned-evidence");
    const openLab=labCard.getByRole("button",{name:/^Open source/});
    await openLab.click();await dialog.getByRole("rowheader",{name:"Haemoglobin",exact:true}).waitFor();
    assert.ok((await dialog.textContent()).includes(pinnedLabId));
    assert.equal(await dialog.getByRole("row").filter({hasText:"Haemoglobin"}).getByRole("cell").first().textContent(),previewHb);
    assert.ok(await dialog.evaluate(el=>el.getBoundingClientRect().width<=document.documentElement.clientWidth),"Pinned source dialog fits phone");
    if(out)await dialog.screenshot({path:join(out,"07-pinned-lab-source-320.png")});
    await dialog.getByRole("button",{name:"Close source"}).click();await dialog.waitFor({state:"hidden"});
    await page.setViewportSize({width:1440,height:900});
    if(out)await tray.screenshot({path:join(out,"07-pinned-evidence-tray.png")});
    await historyCard.getByRole("button",{name:/^Unpin/}).click();await history.getByText("0 cited",{exact:true}).waitFor();
    assert.equal(await tray.locator(".work-pin-card").count(),1);
    assert.equal(await labCard.getAttribute("data-evidence-id"),pinnedLabId);
    const citation=page.getByRole("region",{name:"Clinical evidence citation browser"}).getByRole("checkbox",{name:/^Cite Full blood count/});
    assert.equal(await citation.isChecked(),true);
  }
  await capture("07-reasoning");
  const reasoningLayout=await page.locator(".work-reasoning-grid").evaluate(el=>{
    const a=el.querySelector(".work-evidence").getBoundingClientRect(), b=el.querySelector(".work-diagnosis-fields").getBoundingClientRect();
    return {width:el.getBoundingClientRect().width,a:a.right,b:b.left};
  });
  assert.ok(reasoningLayout.width>900&&reasoningLayout.a<=reasoningLayout.b,"desktop diagnosis needs full-width two-column layout");
  await page.setViewportSize({width:390,height:844});
  await page.getByRole("link",{name:"Jump to diagnosis fields"}).click();
  assert.equal(await page.evaluate(()=>location.hash),"#diagnosis-fields");
  await page.setViewportSize({width:1440,height:900});
  await nav("Case library");
  if(!baseline) {
    await page.getByRole("button",{name:"Resume current encounter",exact:true}).click();
    await page.getByRole("heading",{name:"Presenting patient"}).waitFor();
    await nav("Case library");
  }
  await nav("Reasoning");
  await page.getByLabel("Leading diagnosis").selectOption("unresolved_assessment");
  await page.getByRole("button",{name:"Review submission"}).click();
  if(!baseline){
    const review=page.getByRole("heading",{name:"Evidence to cite"}).locator("..");
    await review.getByRole("listitem").filter({hasText:pinnedLabId}).waitFor();
    assert.equal(await review.getByRole("listitem").filter({hasText:pinnedHistoryId}).count(),0);
  }
  await page.getByRole("button",{name:"Confirm submission"}).click();
  await page.getByRole("heading",{name:"Case feedback"}).waitFor();
  await page.waitForFunction(()=>/Submitted draft saved|Draft conflict/.test(document.querySelector(".work-draft-state")?.textContent||""));
  assert.equal(await page.getByRole("region",{name:"Draft storage"}).getByRole("status").textContent(),"Submitted draft saved","a normal single-tab submission must not create a draft conflict");
  assert.equal(await page.getByRole("region",{name:"Current patient context"}).count(),0);
  if(!baseline){
    const board=page.getByRole("region",{name:"Assessment outcome"});
    await board.getByText("Diagnostic conclusion",{exact:true}).waitFor();
    await board.getByText("Support from cited evidence",{exact:true}).waitFor();
    await board.getByText("Investigation completion",{exact:true}).waitFor();
  }
  await capture("07b-feedback");
  await nav("Learning progress");
  if(!baseline){
    assert.equal(await page.locator("svg.work-progress-segments").count(),3);
    const widths=await page.locator("svg.work-progress-segments").evaluateAll(nodes=>nodes.map(el=>[...el.querySelectorAll("rect")].reduce((sum,r)=>sum+Number(r.getAttribute("width")),0)));
    assert.deepEqual(widths,[100,100,100]);
  }
  await capture("08-progress");
  await nav("Data sources"); await capture("09-data-sources");
  await nav("Developer sandbox"); await capture("10-developer");
  assert.equal(await page.getByRole("region",{name:"Current patient context"}).count(),0);
  assert.deepEqual(pageErrors,[]); assert.deepEqual(external,[]);
  console.log("GUI: actual case library, encounter, interview, examination, ordering/release, reasoning, feedback, progress and developer tools; three viewport widths, two-column layout and mobile jump links passed.");
} finally {
  await browser?.close();
  if(server && server.exitCode===null && server.signalCode===null) {
    const exited=new Promise(resolve=>server.once("exit",resolve)); server.kill(); await exited;
  }
  await rm(temp,{recursive:true,force:true});
}
