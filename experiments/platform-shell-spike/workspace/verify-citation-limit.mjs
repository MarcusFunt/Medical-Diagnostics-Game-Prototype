import { chromium } from "playwright-core";
import { createServer } from "node:net";
import { spawn, spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import { mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import assert from "node:assert/strict";

// Deliberate 65-observation stress case in a fresh fictional database.
// Local authored patient replies only; no model, actual records or service.
const chrome=[process.env.CHROME_PATH,"/usr/bin/chromium","/usr/bin/google-chrome",
 "C:/Program Files/Google/Chrome/Application/chrome.exe","C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"].filter(Boolean).find(existsSync);
if(!chrome)throw Error("Set CHROME_PATH");
const temp=await mkdtemp(join(tmpdir(),"fictional-citation-limit-"));
const probe=createServer();await new Promise(resolve=>probe.listen(0,"127.0.0.1",resolve));
const port=probe.address().port;await new Promise(resolve=>probe.close(resolve));
const cwd=fileURLToPath(new URL("../../playable-slice/",import.meta.url));
const py=process.env.GAME_TEST_PYTHON||process.env.PYTHON||"python";
const env={...process.env,GAME_PORT:String(port),GAME_DB_PATH:join(temp,"game.sqlite3"),LOCALAPPDATA:temp,PYTHON:py,PYTHONDONTWRITEBYTECODE:"1"};
delete env.GAME_PULSE_INSTALL;delete env.GAME_PME_DIR;
let browser,server;
try {
 const prepared=spawnSync(py,["-B","-c",`
import backend,json
boot=backend.handle({"op":"bootstrap","view":"workspace"})
db=boot["database_id"]
a=backend.handle({"op":"start","case_id":"new-renal","command_id":"00000000-0000-4000-8000-000000000001","database_id":db})
assert a["status"]=="committed"
play=a["playthrough_id"];rev=0
for i in range(65):
 r=backend.handle({"op":"command","playthrough_id":play,"kind":"ask_patient","payload":{"question":"What brings you in today?"},"command_id":f"00000000-0000-4000-8000-{i+2:012x}","database_id":db,"expected_revision":rev})
 assert r["receipt"]["status"]=="committed",r["receipt"]["status"]
 rev=r["receipt"]["revision"]
p=backend.handle({"op":"bootstrap","view":"workspace","playthrough_id":play})["projection"]
assert len(p["data"]["clinical"]["evidence"])==65
print(json.dumps({"play":play}))
`],{cwd,env,encoding:"utf8",timeout:120000});
 assert.equal(prepared.status,0,prepared.stderr||prepared.error?.message);
 const play=JSON.parse(prepared.stdout.trim()).play;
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
 await page.goto(`http://127.0.0.1:${port}/workspace/?play=${play}`);
 await page.getByRole("heading",{name:"Presenting patient"}).waitFor();
 await page.getByRole("button",{name:"Reasoning",exact:true}).click();
 const region=page.getByRole("region",{name:"Clinical evidence citation browser"});
 await region.getByRole("checkbox").first().waitFor();
 const checks=region.getByRole("checkbox");assert.equal(await checks.count(),65);
 for(let i=0;i<64;i++)await checks.nth(i).check();
 assert.equal(await checks.nth(64).isDisabled(),true);
 await region.getByText("Citation limit reached. Remove an existing citation before adding another.").waitFor();
 await checks.nth(0).uncheck();assert.equal(await checks.nth(64).isEnabled(),true);
 await checks.nth(64).check();assert.equal(await checks.nth(0).isDisabled(),true);
 await page.getByLabel("Leading diagnosis").selectOption("renal_dysfunction_unspecified");
 await page.getByText("Draft saved",{exact:true}).waitFor();
 await page.reload();await page.getByRole("button",{name:"Reasoning",exact:true}).click();
 await page.getByText("Draft saved",{exact:true}).waitFor();
 await region.getByText(/64 of 65 recorded evidence items cited/).waitFor();
 const tray=page.getByRole("region",{name:"Pinned evidence"});
 await tray.getByText("64 pinned",{exact:true}).waitFor();
 assert.equal(await tray.locator(".work-pin-card").count(),6);
 await tray.getByRole("button",{name:"Show all 64 pinned"}).click();
 const pinnedIds=await tray.locator(".work-pin-card").evaluateAll(nodes=>nodes.map(el=>el.getAttribute("data-evidence-id")));
 assert.equal(pinnedIds.length,64);assert.equal(new Set(pinnedIds).size,64);
 await tray.getByRole("button",{name:"Show first six pinned"}).click();
 assert.equal(await tray.locator(".work-pin-card").count(),6);
 assert.equal(await checks.nth(0).isDisabled(),true);assert.equal(await checks.nth(64).isChecked(),true);
 await page.getByRole("button",{name:"Review submission"}).click();
 await page.getByRole("heading",{name:"Review submission"}).waitFor();
 await page.getByRole("button",{name:"Confirm submission"}).click();
 await page.getByRole("heading",{name:"Case feedback"}).waitFor();
 assert.deepEqual(externalRequests,[]);assert.deepEqual(pageErrors,[]);console.log("65-observation citation-limit, persistence and submission stress check passed.");
} finally {
 if(browser)await browser.close();
 if(server&&server.exitCode===null&&server.signalCode===null){const closed=new Promise(resolve=>server.once("close",resolve));server.kill();await closed;}
 await rm(temp,{recursive:true,force:true,maxRetries:5,retryDelay:200});
}
