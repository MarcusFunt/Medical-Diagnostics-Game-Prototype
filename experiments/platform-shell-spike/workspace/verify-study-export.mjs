import { chromium } from "playwright-core";
import { createServer } from "node:net";
import { spawn } from "node:child_process";
import { existsSync } from "node:fs";
import { mkdtemp, rm, readFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import assert from "node:assert/strict";

// Actual local, fictional workflow. No external provider or normal database.
const chrome=[process.env.CHROME_PATH,"/usr/bin/chromium","/usr/bin/google-chrome",
 "C:/Program Files/Google/Chrome/Application/chrome.exe","C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"].filter(Boolean).find(existsSync);
if(!chrome)throw Error("Set CHROME_PATH");
const temp=await mkdtemp(join(tmpdir(),"clinical-study-export-"));
const probe=createServer();await new Promise(resolve=>probe.listen(0,"127.0.0.1",resolve));
const port=probe.address().port;await new Promise(resolve=>probe.close(resolve));
const cwd=fileURLToPath(new URL("../../playable-slice/",import.meta.url));
const env={...process.env,GAME_PORT:String(port),GAME_DB_PATH:join(temp,"game.sqlite3"),LOCALAPPDATA:temp,
 PYTHON:process.env.GAME_TEST_PYTHON||process.env.PYTHON||"python",PYTHONDONTWRITEBYTECODE:"1"};
delete env.GAME_PULSE_INSTALL;delete env.GAME_PME_DIR;delete env.GAME_DEVELOPER_DB_PATH;
let browser,server;
try {
 server=spawn(process.execPath,["server.mjs"],{cwd,env,stdio:["ignore","pipe","pipe"]});
 let errors="";server.stderr.on("data",data=>{errors+=data.toString();});
 await new Promise((resolve,reject)=>{
  const timer=setTimeout(()=>reject(Error("Server startup timed out: "+errors)),15000);
  server.stdout.on("data",data=>{if(data.toString().includes("preview:")){clearTimeout(timer);resolve();}});
  server.once("exit",code=>{clearTimeout(timer);reject(Error("Server exited "+code+": "+errors));});
 });
 browser=await chromium.launch({executablePath:chrome,headless:true,args:process.platform==="linux"?["--no-sandbox"]:[]});
 const page=await browser.newPage({viewport:{width:1280,height:900}});page.setDefaultTimeout(20000);
 const pageErrors=[];page.on("pageerror",e=>pageErrors.push(e.message));
 const externalRequests=[];page.on("request",request=>{const url=new URL(request.url());if(!["data:","blob:"].includes(url.protocol)&&url.origin!==`http://127.0.0.1:${port}`)externalRequests.push(url.origin);});
 await page.goto(`http://127.0.0.1:${port}/workspace/`);
 await page.getByRole("heading",{name:"Case library",exact:true}).waitFor();


 await page.getByRole("button",{name:"Generate nutritional and neurological assessment",exact:true}).click();
 await page.getByRole("heading",{name:"Presenting patient"}).waitFor();const playUrl=page.url();
 await page.getByRole("button",{name:"Interview",exact:true}).click();
 await page.getByLabel("Question for the patient").fill("Have you had tingling in your hands and trouble with balance and concentration?");
 await page.getByRole("button",{name:"Ask patient"}).click();
 const history=page.getByRole("region",{name:"Interview history",exact:true});
 await history.getByRole("button",{name:/^Cite Patient report/}).waitFor();
 await page.getByRole("button",{name:"Examinations",exact:true}).click();
 const exam=page.getByRole("heading",{name:"Physical examination"}).locator("..");
 await exam.getByRole("listitem").filter({hasText:"Sensation and gait examination"}).getByRole("button",{name:"Examine"}).click();
 const observed=page.getByRole("button",{name:/^Cite Sensation and gait examination/});await observed.waitFor();await observed.click();
 await observed.and(page.locator('[aria-pressed="true"]')).waitFor();
 await page.getByRole("button",{name:"Investigations",exact:true}).click();
 const card=page.getByRole("heading",{name:"Order investigations"}).locator("..");
 assert.equal(await card.getByRole("button",{name:"Order",exact:true}).count(),4);
 const orders=page.getByRole("heading",{name:"Investigation orders"}).locator("..");
 for(const name of ["Full blood count","Serum ferritin"]){await card.getByRole("listitem").filter({hasText:name}).getByRole("button",{name:"Order"}).click();await orders.getByText(name,{exact:true}).waitFor();}
 await page.getByLabel("Investigation category").selectOption("nutrition");
 await page.getByLabel("Search investigations").fill("B12");
 await page.getByText("Showing 1 of 4 investigation choices.",{exact:true}).waitFor();
 await card.getByRole("button",{name:"Order",exact:true}).click();await orders.getByText("Vitamin B12 and folate",{exact:true}).waitFor();
 await page.getByLabel("Search investigations").fill("MMA homocysteine");
 await card.getByRole("button",{name:"Order",exact:true}).click();await orders.getByText("Functional vitamin markers and creatinine",{exact:true}).waitFor();
 await page.getByRole("button",{name:"Advance 5 min",exact:true}).click();await orders.getByText(/^processing.*expected/).nth(3).waitFor();
 await page.getByText("No reports have been released.",{exact:true}).waitFor();
 await page.getByRole("button",{name:"Advance to next expected report (10 min)",exact:true}).click();
 await page.getByRole("rowheader",{name:"Haemoglobin",exact:true}).waitFor();assert.equal(await page.getByRole("rowheader",{name:"Vitamin B12",exact:true}).count(),0);
 await page.getByRole("button",{name:"Advance to next expected report (45 min)",exact:true}).click();
 await page.getByRole("rowheader",{name:"Vitamin B12",exact:true}).waitFor();
 assert.equal(await page.getByRole("rowheader",{name:"Methylmalonic acid",exact:true}).count(),0);
 await page.getByRole("button",{name:"Advance to next expected report (1 h)",exact:true}).click();
 for(const name of ["Methylmalonic acid","Homocysteine","Creatinine"])await page.getByRole("rowheader",{name,exact:true}).waitFor();
 const cite=page.getByRole("button",{name:/^Cite Functional vitamin markers and creatinine/});await cite.click();await cite.and(page.locator('[aria-pressed="true"]')).waitFor();
 await page.getByText("Draft saved",{exact:true}).waitFor();
 if(process.env.GAME_PROOF_DIR)await page.screenshot({path:join(process.env.GAME_PROOF_DIR,"nutrition-investigations.png"),fullPage:true});
 await page.getByRole("button",{name:"Reasoning",exact:true}).click();
 await page.getByText("2 of 6 recorded evidence items cited. Showing 6.",{exact:true}).waitFor();
 await page.getByRole("button",{name:"Investigations",exact:true}).click();
 await page.getByLabel("Investigation category").selectOption("all");
 await page.getByLabel("Search investigations").fill("");
 // First repeat is collected at 5 h 55 min, but not released until 6 h 5 min.
 for(let i=0;i<3;i++)await page.getByRole("button",{name:"Advance 1 h"}).click();
 for(let i=0;i<3;i++)await page.getByRole("button",{name:"Advance 15 min"}).click();
 await page.getByRole("button",{name:"Advance 5 min"}).click();
 const sampleAgain=async (index)=>{
  await card.getByRole("listitem").filter({hasText:"Full blood count"}).getByRole("button",{name:"Order"}).click();
  await page.getByRole("button",{name:/Advance to next expected report/}).click();
  await page.getByRole("rowheader",{name:"Haemoglobin",exact:true}).nth(index).waitFor();
 };
 await sampleAgain(1);
 await page.getByRole("note",{name:"Model time boundary"}).waitFor();
 const activeComparison=page.getByRole("heading",{name:"Compare released measurements"}).locator("..");
 await activeComparison.getByLabel("Measurement to compare").selectOption({label:"Haemoglobin (g/L)"});
 await activeComparison.getByLabel("Observed absolute change").waitFor();
 assert.equal(await activeComparison.getByText(/Follow-up is at or beyond the six-hour authored model boundary/).count(),0);
 // Next sample at 6 h 10 min, then another at 12 h 5 min.
 await sampleAgain(2);
 await activeComparison.getByText(/Follow-up is at or beyond the six-hour authored model boundary/).waitFor();
 for(let i=0;i<5;i++)await page.getByRole("button",{name:"Advance 1 h"}).click();
 for(let i=0;i<2;i++)await page.getByRole("button",{name:"Advance 15 min"}).click();
 for(let i=0;i<2;i++)await page.getByRole("button",{name:"Advance 5 min"}).click();
 await sampleAgain(3);
 await activeComparison.getByText(/Follow-up is at or beyond the six-hour authored model boundary/).waitFor();
 await page.getByRole("button",{name:"Reasoning",exact:true}).click();
 await page.getByText("2 of 9 recorded evidence items cited. Showing 9.",{exact:true}).waitFor();
 assert.equal(await page.getByRole("button",{name:/Download study/}).count(),0);
 await page.getByLabel("Leading diagnosis").selectOption("nutritional_marker_unspecified");
 await page.getByRole("button",{name:"Review submission"}).click();await page.getByRole("button",{name:"Confirm submission"}).click();
 await page.getByRole("heading",{name:"Case feedback"}).waitFor();await page.getByText(/No dietary or absorption etiology/).waitFor();
 await page.getByText("Review the completed encounter timeline and samples",{exact:true}).click();
 const timeline=page.getByRole("heading",{name:"Encounter timeline"}).locator("..");
 await timeline.getByRole("list",{name:"Recorded encounter events"}).waitFor();
 assert.equal(await timeline.getByRole("button",{name:/^Cite/}).count(),0);
 const comparison=page.getByRole("heading",{name:"Compare released measurements"}).locator("..");
 await comparison.getByLabel("Measurement to compare").selectOption({label:"Haemoglobin (g/L)"});
 await comparison.getByLabel("Observed absolute change").waitFor();
 const download=async(label,filename)=>{
   const pending=page.waitForEvent("download");await page.getByRole("button",{name:label,exact:true}).click();
   const result=await pending;assert.match(result.suggestedFilename(),/^fictional-study-/);const file=join(temp,filename);await result.saveAs(file);return readFile(file,"utf-8");
 };
 const json=await download("Download study evidence (JSON)","completed.json"),report=JSON.parse(json);
 assert.equal(report.schema,"fictional-clinical-study-export/1");assert.equal(report.evidence.length,9);assert.equal(report.evidence.filter(x=>x.cited).length,2);
 assert.ok(report.evidence.some(x=>x.label==="Functional vitamin markers and creatinine"&&x.cited&&x.source_ms===300000&&x.at_ms===7200000));
 assert.deepEqual(report.trajectory_scope,{schema:"authored-trajectory-scope/1",horizon_ms:21600000,submission_at_or_beyond_horizon:true});
 const cbc=report.evidence.filter(x=>x.label==="Full blood count").sort((a,b)=>a.source_ms-b.source_ms);
 assert.equal(cbc.length,4);assert.equal(cbc[1].source_ms,21300000);assert.equal(cbc[1].at_ms,21900000);assert.equal(cbc[2].source_ms,22200000);assert.equal(cbc[3].source_ms,43500000);
 const hb=report.sample_changes.find(x=>x.name==="Haemoglobin"&&x.unit==="g/L");assert.ok(hb);
 assert.equal(hb.baseline.evidence_id,cbc[0].id);assert.equal(hb.followup.evidence_id,cbc[3].id);
 assert.equal(hb.absolute_delta,cbc[3].body.measurements.find(x=>x.name==="Haemoglobin").value-cbc[0].body.measurements.find(x=>x.name==="Haemoglobin").value);
 assert.equal(hb.followup_at_or_beyond_horizon,true);
 assert.ok(!json.includes('"clinical_model"')&&!json.includes('"pathologies"')&&!json.includes('"capture":'));
 const markdown=await download("Download study summary (Markdown)","completed.md");assert.match(markdown,/Fictional educational simulation/);assert.match(markdown,/Sensation and gait examination/);assert.match(markdown,/Reference and feedback/);assert.match(markdown,/7200000 ms/);assert.match(markdown,/six-hour authored model boundary/);assert.match(markdown,/Observed sample changes/);
 if(process.env.GAME_PROOF_DIR){await page.screenshot({path:join(process.env.GAME_PROOF_DIR,"study-export-controls.png"),fullPage:true});}
 await page.setViewportSize({width:320,height:844});
 const mobile=await page.evaluate(()=>({w:document.documentElement.scrollWidth,c:document.documentElement.clientWidth}));assert.ok(mobile.w<=mobile.c+1,JSON.stringify(mobile));
 const observedChanges=comparison.getByRole("region",{name:"Observed sample change"});await observedChanges.scrollIntoViewIfNeeded();
 if(process.env.GAME_PROOF_DIR)await observedChanges.screenshot({path:join(process.env.GAME_PROOF_DIR,"completed-sample-comparison-320.png")});
 await page.setViewportSize({width:1280,height:900});

 await page.reload();await page.getByRole("button",{name:"Reasoning",exact:true}).click();await page.getByRole("heading",{name:"Case feedback"}).waitFor();
 assert.equal(await download("Download study evidence (JSON)","restored.json"),json);
 assert.equal(page.url(),playUrl);assert.deepEqual(externalRequests,[]);assert.deepEqual(pageErrors,[]);
 console.log("Completed fictional encounter exports exact JSON/Markdown; pre-submission controls absent and reload byte-identical.");
} finally {
 if(browser)await browser.close();
 if(server&&server.exitCode===null&&server.signalCode===null){const closed=new Promise(resolve=>server.once("close",resolve));server.kill();await closed;}
 await rm(temp,{recursive:true,force:true,maxRetries:5,retryDelay:200});
}
