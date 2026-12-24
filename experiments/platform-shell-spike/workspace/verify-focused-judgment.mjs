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
const temp=await mkdtemp(join(tmpdir(),"clinical-focused-judgment-"));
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



 await page.evaluate(()=>{const original=crypto.randomUUID.bind(crypto);crypto.randomUUID=()=>{crypto.randomUUID=original;return "22f5859e-4ab1-4f90-b2bf-000000000003";};});
 const mixed=page.getByRole("heading",{name:"Mixed practice",exact:true}).locator("..");
 const focused=page.getByRole("heading",{name:"Focused judgment practice",exact:true}).locator("..");
 await mixed.getByRole("button",{name:"Start thirteen-family shared practice",exact:true}).waitFor();
 const featured=mixed.locator(".work-case-featured");await featured.getByRole("button",{name:"Start thirteen-family shared practice",exact:true}).waitFor();
 assert.equal(await mixed.getByRole("button",{name:/Start focused .* judgment practice/}).count(),0);
 for(const name of ["adrenal","thyroid","nutritional"])await focused.getByRole("button",{name:`Start focused ${name} judgment practice`,exact:true}).waitFor();
 await page.getByLabel("Filter clinical cases").fill("new-judgment-thyroid");
 await focused.getByRole("button",{name:"Start focused thyroid judgment practice",exact:true}).waitFor();
 assert.equal(await focused.getByRole("button").count(),1);
 await page.getByRole("button",{name:"Clear filter",exact:true}).click();
 await page.getByRole("button",{name:"Start focused thyroid judgment practice",exact:true}).click();
 await page.getByRole("heading",{name:"Presenting patient"}).waitFor();const playUrl=page.url();
 await page.getByText(/Focused judgment practice. The broad assessment family is known/).waitFor();
 assert.equal(await page.getByText(/Mixed-case practice. The family is withheld/).count(),0);
 await page.getByText(/Laboratory variation is fictional and bounded/).waitFor();
 await page.getByRole("button",{name:"Investigations",exact:true}).click();
 const card=page.getByRole("heading",{name:"Order investigations"}).locator("..");
 await page.getByLabel("Search investigations").fill("TSH");await card.getByRole("button",{name:"Order",exact:true}).click();
 await page.getByRole("heading",{name:"Investigation orders"}).locator("..").getByText(/Thyroid function/).waitFor();
 await page.getByRole("button",{name:/Advance to next expected report/}).click();
 await page.getByText(/fictional-lab-variation\/1:thyroid_function/).waitFor();
 if(process.env.GAME_PROOF_DIR)await page.screenshot({path:join(process.env.GAME_PROOF_DIR,"focused-judgment-thyroid.png"),fullPage:true});
 await page.getByRole("button",{name:"Reasoning",exact:true}).click();
 await page.getByLabel("Leading diagnosis").selectOption("unresolved_assessment");
 await page.getByRole("button",{name:"Review submission"}).click();await page.getByRole("button",{name:"Confirm submission"}).click();await page.getByRole("heading",{name:"Case feedback"}).waitFor();
 await page.getByText(/A deferred conclusion is not yet justified|Released observations support at least one modeled conclusion/).first().waitFor();
 const explanation=page.getByRole("region",{name:"Evidence-bound deferral feedback"});
 await explanation.getByText("Core investigations not cited",{exact:true}).waitFor();
 await explanation.getByText("Thyroid function panel",{exact:true}).waitFor();
 await explanation.getByText(/Grounded history topics cited/).waitFor();
 await page.reload();await page.getByRole("button",{name:"Reasoning",exact:true}).click();await page.getByRole("heading",{name:"Case feedback"}).waitFor();assert.equal(page.url(),playUrl);
 await page.getByRole("button",{name:"Learning progress",exact:true}).click();
 await page.getByRole("heading",{name:"Completed fictional assessments"}).waitFor();
 await page.getByRole("rowheader",{name:"Focused thyroid judgment (v1)",exact:true}).waitFor();
 assert.deepEqual(externalRequests,[]);assert.deepEqual(pageErrors,[]);console.log("Focused thyroid route, known-family wording, measured report, unsupported deferral and restore passed.");
} finally {
 if(browser)await browser.close();
 if(server&&server.exitCode===null&&server.signalCode===null){const closed=new Promise(resolve=>server.once("close",resolve));server.kill();await closed;}
 await rm(temp,{recursive:true,force:true,maxRetries:5,retryDelay:200});
}
