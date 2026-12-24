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
const temp=await mkdtemp(join(tmpdir(),"clinical-timeline-"));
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
 await page.getByRole("button",{name:"Investigations",exact:true}).click();
 const card=page.getByRole("heading",{name:"Order investigations"}).locator("..");
 assert.equal(await card.getByRole("button",{name:"Order",exact:true}).count(),22);
 await page.getByLabel("Search investigations").fill("CBC");
 await page.getByText("Showing 1 of 22 investigation choices.",{exact:true}).waitFor();
 await card.getByRole("button",{name:"Order",exact:true}).click();
 await page.getByRole("status").filter({hasText:/not modeled.*no result/i}).waitFor();
 await page.getByText("No orders.",{exact:true}).waitFor();
 await page.getByRole("button",{name:"Clear investigation filter"}).click();
 await page.getByLabel("Investigation category").selectOption("endocrine");
 assert.equal(await card.getByRole("button",{name:"Order",exact:true}).count(),1);
 await card.getByRole("listitem").filter({hasText:"Basal cortisol and ACTH"}).getByRole("button",{name:"Order"}).click();
 await page.getByRole("heading",{name:"Investigation orders"}).locator("..").getByText("Basal cortisol and ACTH",{exact:true}).waitFor();
 await page.getByRole("button",{name:"View orders",exact:true}).click();
 assert.equal(await page.evaluate(()=>document.activeElement?.id),"clinical-orders");
 await page.getByRole("button",{name:"Clear investigation filter"}).click();
 await page.getByLabel("Search investigations").fill("sodium");
 await page.getByText("Showing 2 of 22 investigation choices.",{exact:true}).waitFor();
 for(const name of ["Sodium and osmolality panel","Spot urine sodium and osmolality"])
   await card.getByRole("listitem").filter({hasText:name}).getByRole("button",{name:"Order"}).click();
 await page.getByRole("button",{name:"Advance 5 min",exact:true}).click();
 await page.getByText("No reports have been released.",{exact:true}).waitFor();
 await page.getByRole("button",{name:"Encounter",exact:true}).click();
 const timeline=page.getByRole("heading",{name:"Encounter timeline"}).locator("..");
 await timeline.getByText("Showing 6 of 6 recorded events.",{exact:true}).waitFor();
 assert.equal(await timeline.getByText("Sample collected",{exact:true}).count(),3);
 assert.equal(await timeline.getByText("Review recorded observation",{exact:true}).count(),0);
 await timeline.getByText(/Current status: processing.*Expected/).first().waitFor();
 await page.getByRole("button",{name:"Investigations",exact:true}).click();
 await page.getByRole("button",{name:"Advance 1 h"}).click();
 await page.getByRole("rowheader",{name:"Cortisol",exact:true}).waitFor();
 await page.getByRole("button",{name:"View released reports",exact:true}).click();
 assert.equal(await page.evaluate(()=>document.activeElement?.id),"clinical-released");
 await page.getByLabel("Search investigations").fill("nonexistent");
 await page.getByText("No matching investigation choices.",{exact:true}).waitFor();
 await page.getByRole("rowheader",{name:"Cortisol",exact:true}).waitFor();
 await page.getByRole("button",{name:"Encounter",exact:true}).click();
 await timeline.getByText("Showing 9 of 9 recorded events.",{exact:true}).waitFor();
 assert.equal(await timeline.getByText("Sample collected",{exact:true}).count(),3);
 assert.equal(await timeline.getByText("Report released",{exact:true}).count(),3);
 const released=timeline.getByRole("listitem").filter({hasText:"Report released"}).filter({hasText:"Basal cortisol and ACTH"});
 await released.getByText("Review recorded observation",{exact:true}).click();
 await released.getByRole("rowheader",{name:"Cortisol",exact:true}).waitFor();
 await page.getByLabel("Timeline category").selectOption("interview");
 await timeline.getByText("No recorded events in this view.").waitFor();
 await page.getByLabel("Timeline category").selectOption("investigation");
 await timeline.getByText("Showing 9 of 9 recorded events.",{exact:true}).waitFor();
 if(process.env.GAME_PROOF_DIR)await page.screenshot({path:join(process.env.GAME_PROOF_DIR,"encounter-timeline-desktop.png"),fullPage:true});
 await page.setViewportSize({width:390,height:844});
 const dimensions=await page.evaluate(()=>({w:document.documentElement.clientWidth,s:document.documentElement.scrollWidth}));assert.ok(dimensions.s<=dimensions.w+1,JSON.stringify(dimensions));
 await timeline.scrollIntoViewIfNeeded();
 if(process.env.GAME_PROOF_DIR)await page.screenshot({path:join(process.env.GAME_PROOF_DIR,"encounter-timeline-mobile.png"),fullPage:true});
 await page.getByRole("button",{name:"Investigations",exact:true}).click();
 await page.getByLabel("Investigation category").selectOption("endocrine");
 await page.getByText("Showing 1 of 22 investigation choices.",{exact:true}).waitFor();
 if(process.env.GAME_PROOF_DIR)await page.screenshot({path:join(process.env.GAME_PROOF_DIR,"investigation-search-mobile.png"),fullPage:true});
 await page.reload();await page.getByRole("button",{name:"Encounter",exact:true}).click();
 await timeline.getByText("Showing 9 of 9 recorded events.",{exact:true}).waitFor();
 assert.equal(page.url(),playUrl);
 await page.getByRole("button",{name:"Reasoning",exact:true}).click();
 await page.getByLabel("Leading diagnosis").selectOption("unresolved_assessment");
 await page.getByRole("checkbox",{name:/Cite Basal cortisol and ACTH/}).check();
 await page.getByRole("button",{name:"Review submission"}).click();
 await page.getByRole("button",{name:"Confirm submission"}).click();
 await page.getByRole("heading",{name:"Case feedback"}).waitFor();
 assert.deepEqual(externalRequests,[]);assert.deepEqual(pageErrors,[]);
 console.log("Eleven-family shared investigation search, actual source-time timeline, mobile and persisted submission passed.");
} finally {
 if(browser)await browser.close();
 if(server&&server.exitCode===null&&server.signalCode===null){const closed=new Promise(resolve=>server.once("close",resolve));server.kill();await closed;}
 await rm(temp,{recursive:true,force:true,maxRetries:5,retryDelay:200});
}
