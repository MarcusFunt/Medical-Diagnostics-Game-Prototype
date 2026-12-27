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
const temp=await mkdtemp(join(tmpdir(),"clinical-overlap-"));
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



 await page.evaluate(()=>{const original=crypto.randomUUID.bind(crypto);crypto.randomUUID=()=>{crypto.randomUUID=original;return "22f5859e-4ab1-4f90-b2bf-000000000000";};});
 await page.getByRole("button",{name:"Start seven-family metabolic and endocrine practice",exact:true}).click();
 await page.getByRole("heading",{name:"Presenting patient"}).waitFor();const playUrl=page.url();
 await page.getByText(/some authored reference causes cannot be established/).waitFor();
 await page.getByRole("button",{name:"Examinations",exact:true}).click();
 const exam=page.getByRole("heading",{name:"Physical examination"}).locator("..");
 assert.equal(await exam.getByRole("button",{name:"Examine",exact:true}).count(),6);
 await exam.getByRole("listitem").filter({hasText:"Sensation and gait examination"}).getByRole("button",{name:"Examine"}).click();
 await page.getByRole("button",{name:/^Cite Sensation and gait examination/}).waitFor();
 await page.getByRole("button",{name:"Investigations",exact:true}).click();
 const card=page.getByRole("heading",{name:"Order investigations"}).locator("..");assert.equal(await card.getByRole("button",{name:"Order",exact:true}).count(),25);
 await page.getByLabel("Search investigations").fill("TSH");await card.getByRole("button",{name:"Order",exact:true}).click();
 await page.getByRole("status").filter({hasText:/not modeled.*no result/i}).waitFor();await page.getByText("No orders.",{exact:true}).waitFor();
 await page.getByLabel("Search investigations").fill("CBC");await card.getByRole("button",{name:"Order",exact:true}).click();const orders=page.getByRole("heading",{name:"Investigation orders"}).locator("..");await orders.getByText("Full blood count",{exact:true}).waitFor();
 await page.getByLabel("Investigation category").selectOption("nutrition");await page.getByLabel("Search investigations").fill("B12");await card.getByRole("button",{name:"Order",exact:true}).click();await orders.getByText("Vitamin B12 and folate",{exact:true}).waitFor();
 await page.getByLabel("Search investigations").fill("MMA");await card.getByRole("button",{name:"Order",exact:true}).click();await orders.getByText("Functional vitamin markers and creatinine",{exact:true}).waitFor();
 await page.getByRole("button",{name:"Advance to next expected report (15 min)",exact:true}).click();
 await page.getByText(/fictional-lab-variation\/1:cbc/).waitFor();await page.getByRole("button",{name:"Advance to next expected report (45 min)",exact:true}).click();
 await page.getByText(/fictional-lab-variation\/1:nutritional_vitamin_markers/).waitFor();await page.getByRole("button",{name:"Advance to next expected report (1 h)",exact:true}).click();
 await page.getByText(/fictional-lab-variation\/1:nutritional_functional_markers/).waitFor();
 await page.getByRole("rowheader",{name:"Methylmalonic acid",exact:true}).waitFor();
 await page.getByRole("button",{name:/^Cite Functional vitamin markers and creatinine/}).click();await page.getByText("Draft saved",{exact:true}).waitFor();
 if(process.env.GAME_PROOF_DIR)await page.screenshot({path:join(process.env.GAME_PROOF_DIR,"overlap-practice-investigations.png"),fullPage:true});
 await page.getByRole("button",{name:"Reasoning",exact:true}).click();await page.getByLabel("Leading diagnosis").selectOption("unresolved_assessment");
 await page.getByRole("button",{name:"Review submission"}).click();await page.getByRole("button",{name:"Confirm submission"}).click();await page.getByRole("heading",{name:"Case feedback"}).waitFor();
 await page.getByRole("button",{name:"Download study evidence (JSON)",exact:true}).waitFor();
 await page.reload();await page.getByRole("button",{name:"Reasoning",exact:true}).click();await page.getByRole("heading",{name:"Case feedback"}).waitFor();assert.equal(page.url(),playUrl);
 assert.deepEqual(externalRequests,[]);assert.deepEqual(pageErrors,[]);console.log("Targeted seven-family shared menu, declined thyroid in nutritional case, measured CBC/vitamin/metabolite release, sole deferral and restore passed.");
} finally {
 if(browser)await browser.close();
 if(server&&server.exitCode===null&&server.signalCode===null){const closed=new Promise(resolve=>server.once("close",resolve));server.kill();await closed;}
 await rm(temp,{recursive:true,force:true,maxRetries:5,retryDelay:200});
}

