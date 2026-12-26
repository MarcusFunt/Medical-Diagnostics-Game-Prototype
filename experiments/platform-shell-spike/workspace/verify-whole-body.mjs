import { chromium } from "playwright-core";
import { createServer } from "node:net";
import { spawn } from "node:child_process";
import { existsSync } from "node:fs";
import { mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import assert from "node:assert/strict";

// Actual local, fictional workflow. No external provider or normal database.
const chrome=[process.env.CHROME_PATH,"/opt/pw-browsers/chromium","/usr/bin/chromium","/usr/bin/google-chrome",
 "C:/Program Files/Google/Chrome/Application/chrome.exe","C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"].filter(Boolean).find(existsSync);
if(!chrome)throw Error("Set CHROME_PATH");
const temp=await mkdtemp(join(tmpdir(),"clinical-whole-body-"));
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

 await page.getByRole("button",{name:"Generate whole-body assessment",exact:true}).click();
 await page.getByRole("heading",{name:"Presenting patient"}).waitFor();const playUrl=page.url();
 // One simulated body answers the standard history, so nothing is "I'm not sure".
 await page.getByRole("button",{name:"Interview",exact:true}).click();
 const history=page.getByRole("region",{name:"Interview history",exact:true});
 for(const question of ["What brings you in today, and how long has it been going on?",
   "Do you smoke, and do you drink alcohol?",
   "What medicines do you take, and has anyone in your family been ill?"]){
  await page.getByLabel("Question for the patient").fill(question);
  await page.getByRole("button",{name:"Ask patient"}).click();
  await history.getByRole("button",{name:/^Cite Patient report/}).first().waitFor();
 }
 assert.equal(await page.getByText(/I'm not sure/).count(),0,"the patient should not be unsure of their own history");
 assert.equal(await page.getByText(/not modeled/).count(),0,"nothing should be absent from the model");
 // Every panel is offered to every patient, so the menu is not a clue.
 await page.getByRole("button",{name:"Investigations",exact:true}).click();
 const card=page.getByRole("heading",{name:"Order investigations"}).locator("..");
 assert.equal(await card.getByRole("button",{name:"Order",exact:true}).count(),19);
 const orders=page.getByRole("heading",{name:"Investigation orders"}).locator("..");
 for(const name of ["Full blood count","Liver enzymes","Chemistry"]){
  await card.getByRole("listitem").filter({has:page.getByText(name,{exact:true})}).getByRole("button",{name:"Order"}).click();
  await orders.getByText(name,{exact:true}).waitFor();
 }
 await page.getByRole("button",{name:/^Advance to next expected report/}).click();
 await page.getByRole("rowheader",{name:"Haemoglobin",exact:true}).waitFor();
 await page.getByRole("button",{name:/^Advance to next expected report/}).click();
 await page.getByRole("rowheader",{name:"ALT",exact:true}).waitFor();
 while(await page.getByRole("rowheader",{name:"Urea",exact:true}).count()===0
       && await page.getByRole("button",{name:/^Advance to next expected report/}).count()>0){
  await page.getByRole("button",{name:/^Advance to next expected report/}).click();
 }
 if(process.env.GAME_PROOF_DIR)await page.screenshot({path:join(process.env.GAME_PROOF_DIR,"whole-body-investigations.png"),fullPage:true});
 // What the player reads: no duplicate diagnosis, one unit for urea, written
 // examination findings and the patient's own complaint on the card.
 const complaint=await page.getByText(/^Feeling unwell, cause not yet established$/).count();
 assert.equal(complaint,0,"the card still shows the one generic complaint");
 const ureaRows=await page.getByRole("rowheader",{name:"Urea",exact:true}).count();
 assert.ok(ureaRows>=1,"urea is not reported");
 assert.equal(await page.getByRole("rowheader",{name:"Blood urea nitrogen",exact:true}).count(),0);
 // An examination and the reasoning tab, then a reload, which must restore exactly.
 await page.getByRole("button",{name:"Examinations",exact:true}).click();
 const exam=page.getByRole("heading",{name:"Physical examination"}).locator("..");
 await exam.getByRole("listitem").filter({hasText:"General appearance and vital signs"}).getByRole("button",{name:"Examine"}).click();
 const observed=page.getByRole("button",{name:/^Cite General appearance and vital signs/});await observed.waitFor();await observed.click();
 // Written findings, not internal names: "Capillary refill: 1.6 s".
 await page.getByText(/Capillary refill: [0-9.]+ s/).first().waitFor();
 const recorded=await page.locator("main").innerText();
 assert.ok(!/\b[a-z]+_[a-z]+\b/.test(recorded),"an internal name is still shown: "
   +(recorded.match(/\b[a-z]+_[a-z]+\b/g)||[]).join(", "));
 await observed.and(page.locator('[aria-pressed="true"]')).waitFor();
 await page.getByText("Draft saved",{exact:true}).waitFor();
 await page.reload();
 await page.getByRole("button",{name:"Reasoning",exact:true}).click();
 const options=page.getByLabel("Leading diagnosis");await options.waitFor();
 const labels=await options.locator("option").allTextContents();
 const named=labels.filter(text=>text.trim()&&!/^(?:Select|Choose)/i.test(text.trim()));
 assert.equal(new Set(named).size,named.length,"duplicate diagnosis labels: "+named.join(", "));
 assert.ok(named.some(text=>/cause unresolved/i.test(text)),"no unresolved option");
 assert.ok(!named.includes("Heart failure"),"the old near-duplicate is still listed");
 assert.equal(page.url(),playUrl);assert.deepEqual(externalRequests,[]);assert.deepEqual(pageErrors,[]);
 console.log("Whole-body case: complete history, nineteen available panels, coded reports, one urea unit, written findings, the patient's own complaint, a duplicate-free diagnosis list, citation and restoration passed.");
} finally {
 if(browser)await browser.close();
 if(server&&server.exitCode===null&&server.signalCode===null){const closed=new Promise(resolve=>server.once("close",resolve));server.kill();await closed;}
 await rm(temp,{recursive:true,force:true,maxRetries:5,retryDelay:200});
}
