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
const shared=process.argv.includes("--shared");
const mode=shared?"shared":"focused";
const temp=await mkdtemp(join(tmpdir(),"clinical-keyboard-"+mode+"-"));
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




 // Keyboard activation (programmatic focus isolates each control; skip link is actual sequential Tab).
 let checks=0;
 const widths=[320,390,1280];
 async function layout(section){
  for(const width of widths){
   await page.setViewportSize({width,height:844});
   const dimensions=await page.evaluate(()=>({w:document.documentElement.clientWidth,s:document.documentElement.scrollWidth}));
   if(dimensions.s>dimensions.w+1){
    if(process.env.GAME_PROOF_DIR)await page.screenshot({path:join(process.env.GAME_PROOF_DIR,mode+"-"+section+"-"+width+"-overflow.png"),fullPage:true});
    throw Error(section+" horizontally overflows viewport "+width+": "+JSON.stringify(dimensions));
   }
   checks++;
  }
  await page.setViewportSize({width:390,height:844});
 }
 async function activate(locator){
  await locator.focus();
  assert.ok(await locator.evaluate(el=>document.activeElement===el),"keyboard control not focusable");
  await page.keyboard.press("Enter");
 }
 async function section(name){
  const nav=page.getByRole("navigation",{name:"Workspace sections"});
  await activate(nav.getByRole("button",{name,exact:true}));
  await page.getByRole("heading",{level:1,name,exact:true}).waitFor();
  await page.waitForFunction(()=>document.activeElement===document.querySelector("main h1"));
  assert.equal(await nav.getByRole("button",{name,exact:true}).getAttribute("aria-current"),"page");
  await layout(name.toLowerCase().replaceAll(" ","-"));
 }
 await page.keyboard.press("Tab");
 assert.equal(await page.evaluate(()=>document.activeElement?.textContent?.trim()),"Skip to workspace");
 await page.keyboard.press("Enter");
 await page.waitForFunction(()=>document.activeElement?.id==="main-content");
 await layout("case-library");
 await page.evaluate(seed=>{const original=crypto.randomUUID.bind(crypto);crypto.randomUUID=()=>{crypto.randomUUID=original;return seed;};},shared?"22f5859e-4ab1-4f90-b2bf-00000000000e":"22f5859e-4ab1-4f90-b2bf-000000000003");
 await activate(page.getByRole("button",{name:shared?"Start thirteen-family shared practice":"Start focused thyroid judgment practice",exact:true}));
 await page.getByRole("heading",{name:"Presenting patient"}).waitFor();
 await layout("encounter");
 await section("Patient interview");
 await section("Examinations");
 await section("Investigations");
 const card=page.getByRole("heading",{name:"Order investigations"}).locator("..");
 await page.getByLabel("Search investigations").focus();
 await page.keyboard.type(shared?"CBC":"TSH");
 await activate(card.getByRole("button",{name:"Order",exact:true}));
 await page.getByRole("heading",{name:"Investigation orders"}).locator("..").getByText(shared?"Full blood count":"Thyroid function panel",{exact:true}).waitFor();
 await activate(page.getByRole("button",{name:/Advance to next expected report/}));
 await page.getByText(shared?/fictional-lab-variation\/1:cbc/:/fictional-lab-variation\/1:thyroid_function/).waitFor();
 await activate(page.getByRole("button",{name:"View released reports",exact:true}));
 assert.equal(await page.evaluate(()=>document.activeElement?.id),"clinical-released");
 await layout("released-report");
 if(process.env.GAME_PROOF_DIR){
  await page.setViewportSize({width:320,height:844});
  await page.screenshot({path:join(process.env.GAME_PROOF_DIR,mode+"-released-report-320.png")});
  await page.setViewportSize({width:390,height:844});
 }
 await section("Encounter");
 await section("Reasoning");
 await page.getByLabel("Leading diagnosis").focus();
 await page.getByLabel("Leading diagnosis").selectOption("unresolved_assessment");
 await page.getByRole("button",{name:"Review submission"}).waitFor();
 await activate(page.getByRole("button",{name:"Review submission"}));
 await activate(page.getByRole("button",{name:"Confirm submission"}));
 await page.getByRole("heading",{name:"Case feedback"}).waitFor();
 await layout("feedback");
 await section("Learning progress");
 await section("Data sources");
 assert.deepEqual(externalRequests,[]);assert.deepEqual(pageErrors,[]);
 console.log(mode+": keyboard control, section focus and "+checks+" responsive section/width checks passed.");
} finally {
 if(browser)await browser.close();
 if(server&&server.exitCode===null&&server.signalCode===null){const closed=new Promise(resolve=>server.once("close",resolve));server.kill();await closed;}
 await rm(temp,{recursive:true,force:true,maxRetries:5,retryDelay:200});
}
