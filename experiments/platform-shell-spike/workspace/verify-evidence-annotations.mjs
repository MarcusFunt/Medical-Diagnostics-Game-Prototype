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
const chrome=[process.env.CHROME_PATH,"/usr/bin/chromium","/usr/bin/google-chrome",
 "C:/Program Files/Google/Chrome/Application/chrome.exe","C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"].filter(Boolean).find(existsSync);
if(!chrome)throw Error("Set CHROME_PATH");
const temp=await mkdtemp(join(tmpdir(),"clinical-cancellation-"));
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
 // Pin one ordinary generation request to fictional adrenal seed 3.
 await page.evaluate(()=>{const original=crypto.randomUUID.bind(crypto);crypto.randomUUID=()=>{crypto.randomUUID=original;return "22f5859e-4ab1-4f90-b2bf-000000000003";};});
 await page.getByRole("button",{name:"Start eleven-family shared practice",exact:true}).click();
 await page.getByRole("heading",{name:"Presenting patient"}).waitFor();
 const playUrl=page.url();

 await page.getByRole("button",{name:"Interview",exact:true}).click();
 const history=page.getByRole("region",{name:"Interview history",exact:true});
 for(let i=0;i<2;i++){
   await page.getByLabel("Question for the patient").fill("Have you had nausea?");
   await page.getByRole("button",{name:"Ask patient"}).click();
   await history.getByRole("button",{name:/^Cite Patient report/}).nth(i).waitFor();
 }
 const historyButtons=history.getByRole("button",{name:/^Cite Patient report/});
 const first=await historyButtons.nth(0).getAttribute("aria-label"), second=await historyButtons.nth(1).getAttribute("aria-label");
 assert.notEqual(first,second,"Repeated questions must retain distinct evidence IDs");
 await historyButtons.nth(0).click();await historyButtons.nth(0).and(page.locator('[aria-pressed="true"]')).waitFor();
 assert.equal(await historyButtons.nth(1).getAttribute("aria-pressed"),"false");
 await page.getByRole("button",{name:"Examinations",exact:true}).click();
 const exam=page.getByRole("button",{name:"Examine",exact:true}).first();await exam.click();
 const examCite=page.getByRole("button",{name:/^Cite General appearance and vital signs/});await examCite.waitFor();await examCite.click();
 await examCite.and(page.locator('[aria-pressed="true"]')).waitFor();
 await page.getByRole("button",{name:"Investigations",exact:true}).click();
 const card=page.getByRole("heading",{name:"Order investigations"}).locator("..");
 await page.getByLabel("Search investigations").fill("cortisol");
 await card.getByRole("button",{name:"Order",exact:true}).click();
 const orders=page.getByRole("heading",{name:"Investigation orders"}).locator("..");
 await orders.getByText("Basal cortisol and ACTH",{exact:true}).waitFor();
 assert.equal(await page.getByRole("button",{name:/^Cite Basal cortisol/}).count(),0);
 await page.getByRole("button",{name:"Advance 1 h"}).click();
 const lab=page.getByRole("button",{name:/^Cite Basal cortisol/});await lab.waitFor();await lab.click();
 await lab.and(page.locator('[aria-pressed="true"]')).waitFor();
 await page.getByText("Draft saved",{exact:true}).waitFor();
 if(process.env.GAME_PROOF_DIR)await page.screenshot({path:join(process.env.GAME_PROOF_DIR,"released-evidence-cited.png"),fullPage:true});
 await page.getByRole("button",{name:"Reasoning",exact:true}).click();
 await page.getByText("3 of 4 recorded evidence items cited. Showing 4.",{exact:true}).waitFor();
 await page.getByLabel("Evidence category").selectOption("cited");
 assert.equal(await page.getByRole("checkbox",{name:/^Cite /}).count(),3);
 await page.getByRole("textbox",{name:"Reasoning",exact:true}).fill("My observation notes, not a result.");
 await page.getByText("Draft saved",{exact:true}).waitFor();
 await page.reload();await page.getByRole("button",{name:"Reasoning",exact:true}).click();
 await page.getByText("3 of 4 recorded evidence items cited. Showing 4.",{exact:true}).waitFor();
 assert.equal(await page.getByRole("textbox",{name:"Reasoning",exact:true}).inputValue(),"My observation notes, not a result.");
 await page.getByRole("button",{name:"Investigations",exact:true}).click();
 await lab.and(page.locator('[aria-pressed="true"]')).waitFor();await lab.click();
 await lab.and(page.locator('[aria-pressed="false"]')).waitFor();
 await page.getByText("Draft saved",{exact:true}).waitFor();
 await page.getByRole("button",{name:"Reasoning",exact:true}).click();
 await page.getByText("2 of 4 recorded evidence items cited. Showing 4.",{exact:true}).waitFor();
 await page.getByLabel("Leading diagnosis").selectOption("unresolved_assessment");
 await page.getByRole("button",{name:"Review submission"}).click();
 await page.getByRole("button",{name:"Confirm submission"}).click();
 await page.getByRole("heading",{name:"Case feedback"}).waitFor();
 await page.getByRole("button",{name:"Patient interview",exact:true}).click();
 assert.equal(await history.getByRole("button",{name:/^Cite Patient report/}).count(),0);
 assert.equal(page.url(),playUrl);
 await page.getByRole("button",{name:"Case library",exact:true}).click();
 await page.getByRole("button",{name:"Start eleven-family shared practice",exact:true}).click();
 await page.waitForURL(url=>url.href!==playUrl);
 await page.getByRole("heading",{name:"Presenting patient"}).waitFor();
 await page.getByRole("button",{name:"Reasoning",exact:true}).click();
 await page.getByText("0 of 0 recorded evidence items cited. Showing 0.",{exact:true}).waitFor();
 assert.equal(await page.getByRole("textbox",{name:"Reasoning",exact:true}).inputValue(),"");
 assert.deepEqual(externalRequests,[]);assert.deepEqual(pageErrors,[]);
 console.log("Evidence annotation through exact interview/exam/released investigation, draft reload, removal and completed encounter passed.");
} finally {
 if(browser)await browser.close();
 if(server&&server.exitCode===null&&server.signalCode===null){const closed=new Promise(resolve=>server.once("close",resolve));server.kill();await closed;}
 await rm(temp,{recursive:true,force:true,maxRetries:5,retryDelay:200});
}
