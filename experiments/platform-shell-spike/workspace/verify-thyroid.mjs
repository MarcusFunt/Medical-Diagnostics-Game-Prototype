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
const temp=await mkdtemp(join(tmpdir(),"clinical-thyroid-"));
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

 await page.getByRole("button",{name:"Generate thyroid-marker assessment",exact:true}).click();
 await page.getByRole("heading",{name:"Presenting patient"}).waitFor();
 const playUrl=page.url();
 await page.getByRole("button",{name:"Interview",exact:true}).click();
 await page.getByLabel("Question for the patient").fill("Have you been feeling cold or hot, had palpitations, or had trouble concentrating?");
 await page.getByRole("button",{name:"Ask patient"}).click();
 await page.getByRole("region",{name:"Interview history",exact:true}).getByRole("button",{name:/^Cite Patient report/}).waitFor();
 await page.getByRole("button",{name:"Examinations",exact:true}).click();
 const exam=page.getByRole("heading",{name:"Physical examination"}).locator("..");
 assert.equal(await exam.getByRole("button",{name:"Examine",exact:true}).count(),2);
 await exam.getByRole("listitem").filter({hasText:"General appearance"}).getByRole("button",{name:"Examine"}).click();
 await page.getByRole("button",{name:/^Cite General appearance/}).waitFor();
 await page.getByRole("button",{name:"Investigations",exact:true}).click();
 const card=page.getByRole("heading",{name:"Order investigations"}).locator("..");
 assert.equal(await card.getByRole("button",{name:"Order",exact:true}).count(),1);
 await page.getByLabel("Search investigations").fill("TSH free T4");
 await page.getByLabel("Investigation category").selectOption("endocrine");
 await page.getByText("Showing 1 of 1 investigation choices.",{exact:true}).waitFor();
 await card.getByRole("button",{name:"Order",exact:true}).click();
 const orders=page.getByRole("heading",{name:"Investigation orders"}).locator("..");
 await orders.getByText("Thyroid function panel",{exact:true}).waitFor();
 await page.getByRole("button",{name:"Advance 5 min",exact:true}).click();
 await orders.getByText(/^processing.*expected/).waitFor();
 await page.getByText("No reports have been released.",{exact:true}).waitFor();
 await page.getByRole("button",{name:"Advance 1 h"}).click();
 for(const name of ["TSH","Free T4","Free T3"])await page.getByRole("rowheader",{name,exact:true}).waitFor();
 await page.getByText(/authored-thyroid-function\/1/).waitFor();
 await page.getByText(/not analyzer-calibrated/).waitFor();
 const lab=page.getByRole("button",{name:/^Cite Thyroid function panel/});await lab.click();
 await lab.and(page.locator('[aria-pressed="true"]')).waitFor();
 await page.getByText("Draft saved",{exact:true}).waitFor();
 if(process.env.GAME_PROOF_DIR)await page.screenshot({path:join(process.env.GAME_PROOF_DIR,"thyroid-investigations.png"),fullPage:true});
 await page.getByRole("button",{name:"Reasoning",exact:true}).click();
 await page.getByText("1 of 3 recorded evidence items cited. Showing 3.",{exact:true}).waitFor();
 await page.getByLabel("Leading diagnosis").selectOption("thyroid_low_marker_unspecified");
 await page.getByRole("button",{name:"Review submission"}).click();
 await page.getByRole("button",{name:"Confirm submission"}).click();
 await page.getByRole("heading",{name:"Case feedback"}).waitFor();
 await page.getByText(/No thyroid autoantibodies, imaging, assay interference/).waitFor();
 await page.reload();await page.getByRole("button",{name:"Reasoning",exact:true}).click();
 await page.getByRole("heading",{name:"Case feedback"}).waitFor();
 assert.equal(page.url(),playUrl);assert.deepEqual(externalRequests,[]);assert.deepEqual(pageErrors,[]);
 console.log("Thyroid-focused route, bounded history/exam, exact panel release, evidence annotation and submission restoration passed.");
} finally {
 if(browser)await browser.close();
 if(server&&server.exitCode===null&&server.signalCode===null){const closed=new Promise(resolve=>server.once("close",resolve));server.kill();await closed;}
 await rm(temp,{recursive:true,force:true,maxRetries:5,retryDelay:200});
}
