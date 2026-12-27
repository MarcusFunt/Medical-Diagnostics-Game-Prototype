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
const shared=false;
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




 await page.getByRole("button",{name:"Generate varied anaemia assessment",exact:true}).waitFor();
 const initialPublished=await page.locator("#library-published li").count();
 console.log(`Initial published cases: ${initialPublished}`);
 assert.ok(initialPublished<20);
 const generated=[];
 for(let i=0;i<23;i++){
  if(i)await page.getByRole("button",{name:"Case library",exact:true}).click();
  await page.getByRole("heading",{name:"Case library",exact:true}).waitFor();
  await page.getByRole("button",{name:"Generate varied anaemia assessment",exact:true}).click();
  await page.getByRole("heading",{name:"Presenting patient"}).waitFor();
  const play=new URL(page.url()).searchParams.get("play");assert.ok(play&&!generated.includes(play));generated.push(play);
 }
 await page.getByRole("button",{name:"Case library",exact:true}).click();
 const saved=page.getByRole("heading",{name:"Saved encounters",exact:true}).locator("../..");
 await saved.getByText("Showing 20 of 23 matching saved encounters.",{exact:true}).waitFor();
 assert.equal(await saved.getByRole("button",{name:/^Open encounter/}).count(),20);
 const published=page.getByRole("heading",{name:"Published cases",exact:true}).locator("..");
 const publishedTotal=initialPublished+23;
 await published.getByText(`Showing 20 of ${publishedTotal} matching published cases.`,{exact:true}).waitFor();
 await saved.getByRole("button",{name:"Show more saved encounters (3 remaining)",exact:true}).click();
 await saved.getByText("Showing 23 of 23 matching saved encounters.",{exact:true}).waitFor();
 await published.getByRole("button",{name:`Show more published cases (${publishedTotal-20} remaining)`,exact:true}).click();
 await published.getByText(`Showing ${publishedTotal} of ${publishedTotal} matching published cases.`,{exact:true}).waitFor();
 await page.getByLabel("Filter saved encounters by status").selectOption("encounter_complete");
 await saved.getByText("No saved encounters match this filter.",{exact:true}).waitFor();
 await page.getByLabel("Filter saved encounters by status").selectOption("all");
 await saved.getByText("Showing 20 of 23 matching saved encounters.",{exact:true}).waitFor();
 await page.getByLabel("Filter clinical cases").fill(generated[0]);
 await saved.getByText("Showing 1 of 1 matching saved encounters.",{exact:true}).waitFor();
 await saved.getByRole("button",{name:/^Open encounter/}).click();
 await page.getByRole("heading",{name:"Presenting patient"}).waitFor();
 assert.equal(new URL(page.url()).searchParams.get("play"),generated[0]);
 await page.reload();await page.getByRole("heading",{name:"Presenting patient"}).waitFor();
 assert.equal(new URL(page.url()).searchParams.get("play"),generated[0]);
 await page.getByRole("button",{name:"Case library",exact:true}).click();
 await page.setViewportSize({width:320,height:844});
 const dims=await page.evaluate(()=>({w:document.documentElement.scrollWidth,c:document.documentElement.clientWidth}));assert.ok(dims.w<=dims.c+1,JSON.stringify(dims));
 if(process.env.GAME_PROOF_DIR){await saved.scrollIntoViewIfNeeded();await page.screenshot({path:join(process.env.GAME_PROOF_DIR,"case-library-23-mobile.png")});}
 assert.deepEqual(pageErrors,[]);assert.deepEqual(externalRequests,[]);
 console.log(`23 actual fictional saved encounters and ${publishedTotal} published cases verified; bounded windows, full search, reload and mobile layout passed.`);
} catch(error){
 if(browser&&process.env.GAME_PROOF_DIR){const pages=browser.contexts().flatMap(c=>c.pages());if(pages.length)await pages[0].screenshot({path:join(process.env.GAME_PROOF_DIR,"library-failure.png"),fullPage:true}).catch(()=>{});}
 throw error;
} finally {
 if(browser)await browser.close();
 if(server&&server.exitCode===null&&server.signalCode===null){const closed=new Promise(resolve=>server.once("close",resolve));server.kill();await closed;}
 await rm(temp,{recursive:true,force:true,maxRetries:5,retryDelay:200});
}

