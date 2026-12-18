import {createRequire} from "node:module";
import assert from "node:assert/strict";
import fs from "node:fs/promises";
import path from "node:path";
import {performance} from "node:perf_hooks";
const {chromium}=createRequire(process.env.PME_PACKAGE_JSON)("@playwright/test");
const base=process.env.GAME_TEST_ORIGIN, out=process.env.PME_TEST_OUT;
const results={},measurements={},violations=[],errors=[];
const extension=path.join(out,"zoom-extension");await fs.mkdir(extension,{recursive:true});
await fs.writeFile(path.join(extension,"manifest.json"),JSON.stringify({manifest_version:3,name:"Local QA zoom",version:"1.0",permissions:["tabs"],background:{service_worker:"worker.js"}}));
await fs.writeFile(path.join(extension,"worker.js"),"chrome.runtime.onInstalled.addListener(()=>{});");
const context=await chromium.launchPersistentContext(path.join(out,"chrome-profile"),{channel:"chromium",headless:true,viewport:{width:1440,height:1000},args:["--disable-extensions-except="+extension,"--load-extension="+extension]});
const page=context.pages()[0];let sw=context.serviceWorkers()[0]||await context.waitForEvent("serviceworker",{timeout:15000});
await page.exposeFunction("__csp",e=>violations.push(e));
await page.addInitScript(()=>{document.addEventListener("securitypolicyviolation",e=>window.__csp(e.violatedDirective));});
page.on("pageerror",e=>errors.push(e.message));
const write=()=>fs.writeFile(path.join(out,"stage4-browser.json"),JSON.stringify({results,measurements,violations,errors},null,2));
async function check(name,fn){let t=performance.now();try{await fn();results[name]="PASS";}catch(e){results[name]="FAIL: "+e.message;console.error(name,e.message);}measurements[name+"_seconds"]=(performance.now()-t)/1000;await write();}
const selected=()=>new URL(page.url()).searchParams.get("play");
async function bootstrap(id=selected()){return (await page.request.get(base+"/api/bootstrap?play="+encodeURIComponent(id||""))).json();}
async function ready(ms){await page.locator('#physiology-monitor[data-monitor-state="ready"][data-source-ms="'+ms+'"]').waitFor({timeout:130000});}
async function start(){await page.getByRole("button",{name:"Start a new play of Fixture-A"}).click();await ready(0);return selected();}
async function focusTab(selector,max=60){
  await page.locator(selector).waitFor({state:"visible"});
  await page.waitForFunction(selector=>{
    const e=document.querySelector(selector);
    return e && !e.disabled && !e.closest("[hidden]");
  },selector,{timeout:130000});
  for(let n=0;n<max;n++){
    if(await page.locator(selector).evaluate(e=>e===document.activeElement)){
      const focus=await page.locator(selector).evaluate(e=>({outline:getComputedStyle(e).outlineStyle,width:getComputedStyle(e).outlineWidth,visible:e.getBoundingClientRect().width>0}));
      assert(focus.visible&&focus.outline!=="none"&&focus.width!=="0px",JSON.stringify(focus));return n;
    }
    await page.keyboard.press("Tab");
  }
  throw Error("Keyboard could not reach "+selector);
}
async function keyClick(selector){await focusTab(selector);await page.keyboard.press("Enter");}
async function status(s){await page.waitForFunction(s=>document.querySelector("#notice").textContent.includes(s),s,{timeout:130000});}
async function zoom(n){const z=await sw.evaluate(async({base,n})=>{const tabs=await chrome.tabs.query({});const tab=tabs.find(t=>t.url?.startsWith(base));await chrome.tabs.setZoom(tab.id,n);return await chrome.tabs.getZoom(tab.id);},{base,n});assert.equal(z,n);return z;}
let first;
try{
 await page.goto(base);
 await check("pme_failure_has_polite_live_status",async()=>{
   await page.route("**/patient-monitor.iife.js",route=>route.abort());
   try{
     await page.getByRole("button",{name:"Start a new play of Fixture-A"}).click();
     await page.waitForFunction(()=>document.querySelector("#pme-measurements").textContent.includes("PME visualization unavailable."),null,{timeout:10000});
     assert.match(await page.locator("#pulse-values").innerText(),/Heart rate[\s\S]+Respiratory rate/);
     assert.equal(await page.locator("#pme-screen").getAttribute("aria-hidden"),"true");
     assert.equal(await page.locator("#pme-screen .monitor-host").count(),0);
     assert.equal(await page.locator("#pme-measurements").getAttribute("aria-hidden"),"true");
     const liveStatus=page.locator("#pme-renderer-status");
     assert.equal(await liveStatus.count(),1,"PME failure needs a dedicated live status region");
     assert.equal(await liveStatus.getAttribute("role"),"status");
     assert.equal(await liveStatus.getAttribute("aria-live"),"polite");
     assert.equal(await liveStatus.getAttribute("aria-atomic"),"true");
     assert.match(await liveStatus.innerText(),/PME visualization unavailable/);
   }finally{await page.unroute("**/patient-monitor.iife.js");await page.goto(base);}
 });
 await check("keyboard_skip_link",async()=>{
   const before=await page.evaluate(()=>({href:location.href,historyLength:history.length}));
   await page.keyboard.press("Tab");
   assert.equal(await page.locator(".skip-link").evaluate(e=>e===document.activeElement),true);
   assert.match(await page.locator(".skip-link").innerText(),/skip to main content/i);
   const focused=await page.locator(".skip-link").evaluate(e=>{const r=e.getBoundingClientRect();return {left:r.left,top:r.top,right:r.right,bottom:r.bottom,width:r.width,height:r.height,viewportWidth:innerWidth,viewportHeight:innerHeight,outline:getComputedStyle(e).outlineStyle,outlineWidth:getComputedStyle(e).outlineWidth};});
   assert(focused.width>0&&focused.height>0&&focused.right>0&&focused.bottom>0&&focused.left<focused.viewportWidth&&focused.top<focused.viewportHeight&&focused.outline!=="none"&&focused.outlineWidth!=="0px",JSON.stringify(focused));
   await page.keyboard.press("Enter");
   assert.equal(await page.evaluate(()=>document.activeElement.id),"main-content");
   assert.deepEqual(await page.evaluate(()=>({href:location.href,historyLength:history.length})),before,"Skip link activation must not create a same-document history entry.");
 });
 await check("keyboard_start",async()=>{
   let releaseStart,startRouteSeen=false,routeContinued;const startGate=new Promise(resolve=>releaseStart=resolve);
   const startRouteHandled=new Promise(resolve=>routeContinued=resolve);
   await page.route("**/api/start",async route=>{startRouteSeen=true;await startGate;try{await route.continue();}finally{routeContinued();}});
   try{
     await keyClick("#catalog button");
     await page.waitForFunction(()=>document.querySelector("#notice").textContent.includes("Starting a new play of Fixture-A"));
     assert.equal(await page.locator("#physiology-monitor").getAttribute("aria-busy"),"true");
   }finally{releaseStart();if(startRouteSeen)await startRouteHandled;await page.unroute("**/api/start");}
   await ready(0);first=selected();assert(first);assert.equal(await page.locator("#physiology-monitor").getAttribute("aria-busy"),"false");
 });
 await check("lost_wait_response",async()=>{
   let sent,releaseWait;const waitGate=new Promise(resolve=>releaseWait=resolve);
   await page.route("**/api/action",async route=>{
     const b=route.request().postDataJSON();if(b.kind!=="wait")return route.continue();
     sent=b;await waitGate;const r=await route.fetch({timeout:130000});assert.equal((await r.json()).receipt.status,"committed");await route.abort();
   });
   await keyClick("#wait-1");
   try{
     await page.waitForFunction(()=>document.querySelector("#notice").textContent.includes("Advancing time"));
     assert.equal(await page.locator("#physiology-monitor").getAttribute("aria-busy"),"true");
   }finally{releaseWait();}
   await page.locator("#retry-command").waitFor({state:"visible"});
   assert.equal((await bootstrap()).projection.elapsed_ms,1000);
   assert(await page.locator("#wait-5").isDisabled());
   await page.unroute("**/api/action");
   await page.reload();
   await page.locator("#retry-command").waitFor({state:"visible"});
   assert.equal((await bootstrap()).projection.elapsed_ms,1000);
   assert(await page.locator("#wait-5").isDisabled());
   let retry;
   await page.route("**/api/action",async route=>{retry=route.request().postDataJSON();await route.continue();});
   await page.keyboard.press("Enter");await ready(1000);await page.unroute("**/api/action");assert.equal(await page.locator("#physiology-monitor").getAttribute("aria-busy"),"false");
   assert.deepEqual(retry,sent);assert.equal((await bootstrap()).projection.elapsed_ms,1000);
 });
 await check("failed_before_send",async()=>{
   await page.route("**/api/action",route=>route.abort());await keyClick("#order-t");
   await page.locator("#retry-command").waitFor({state:"visible"});assert(!((await bootstrap()).projection.data.orders.T));
   await page.unroute("**/api/action");await page.keyboard.press("Enter");await status("Saved: order tests");
   assert((await bootstrap()).projection.data.orders.T);
 });
 await check("keyboard_release_inspect_submit_review",async()=>{
   await keyClick("#order-a");await page.waitForFunction(()=>document.querySelector("#order-a").disabled&&!document.querySelector("#wait-9").disabled);await status("Saved: order tests");
   await keyClick("#wait-9");await ready(9000);
   await keyClick('#orders button[data-item="T"]');await page.locator("#artifact").waitFor({state:"visible"});await status("Saved: open artifact");await page.waitForFunction(()=>!document.querySelector("#leading").disabled);
   await focusTab("#plot");
   await focusTab("#leading");await page.keyboard.press("ArrowDown");
   await page.keyboard.press("Tab");await page.keyboard.press("Tab");await page.keyboard.type("Engineering fixture QA");
   await keyClick('#diagnosis-form button[type="submit"]');await page.locator("#review-form").waitFor();await page.waitForFunction(()=>!document.querySelector("#review-form select").disabled);
   await focusTab('#review-form select');await page.keyboard.press("ArrowDown");await page.keyboard.press("Tab");await page.keyboard.type("Keyboard review");
   const expected=await page.locator('#review-form select').inputValue(); const comment=await page.locator('#review-form textarea').inputValue(); assert.equal(comment,"Keyboard review"); await keyClick('#review-form button[type="submit"]');await page.getByText("Post-case review: submitted").waitFor();
   const p=(await bootstrap()).projection;assert.equal(p.elapsed_ms,9000);assert.equal(p.data.review.status,"submitted");assert.equal(p.data.review.rating,Number(expected));assert.equal(p.data.review.comment,comment);
 });
 await check("actual_200_percent_zoom",async()=>{
   const old=await page.evaluate(()=>({width:innerWidth,dpr:devicePixelRatio}));
   measurements.zoom=await zoom(2);
   await page.waitForFunction(old=>devicePixelRatio>=old.dpr*1.99&&innerWidth<=old.width*.51,old);
   const now=await page.evaluate(()=>({width:innerWidth,dpr:devicePixelRatio,scroll:document.documentElement.scrollWidth}));
   measurements.zoom_before=old;measurements.zoom_after=now;assert(now.scroll<=now.width+1,JSON.stringify(now));
   await page.screenshot({path:path.join(out,"zoom200-debrief.png"),fullPage:true});
   await keyClick("#catalog button");await ready(0);
   await page.evaluate(()=>{
     document.querySelector("#leading").value="DX-A";
     document.querySelector("#alternative").value="DX-B";
     document.querySelector("#reasoning").value="prior encounter reasoning draft";
     document.querySelector("#question").value="prior encounter question draft";
   });
   await keyClick("#wait-1");await ready(1000);
   assert.equal(await page.locator("#leading").inputValue(),"DX-A");
   assert.equal(await page.locator("#alternative").inputValue(),"DX-B");
   assert.equal(await page.locator("#reasoning").inputValue(),"prior encounter reasoning draft");
   assert.equal(await page.locator("#question").inputValue(),"prior encounter question draft");
   await keyClick("#catalog button");await ready(0);
   assert.equal(await page.locator("#leading").inputValue(),"");
   assert.equal(await page.locator("#alternative").inputValue(),"");
   assert.equal(await page.locator("#reasoning").inputValue(),"");
   assert.equal(await page.locator("#question").inputValue(),"");
   await keyClick("#wait-1");await ready(1000);
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
   await page.screenshot({path:path.join(out,"zoom200-monitor.png"),fullPage:true});await zoom(1);
 });
 await check("keyboard_skip",async()=>{
   await focusTab("#leading");await page.keyboard.press("ArrowDown");await keyClick('#diagnosis-form button[type="submit"]');
   await page.locator("#skip-review").waitFor();await keyClick("#skip-review");
   await page.getByText("Post-case review: skipped").waitFor();
   assert.equal((await bootstrap()).projection.data.review.status,"skipped");
 });
 await check("lost_start_response",async()=>{
   const old=(await bootstrap()).sessions.length;let sent;
   await page.route("**/api/start",async route=>{sent=route.request().postDataJSON();const r=await route.fetch();assert.equal((await r.json()).status,"committed");await route.abort();});
   await keyClick("#catalog button");await page.locator("#retry-command").waitFor({state:"visible"});
   await page.unroute("**/api/start");let retry;await page.route("**/api/start",route=>{retry=route.request().postDataJSON();return route.continue();});
   await page.keyboard.press("Enter");await ready(0);await page.unroute("**/api/start");
   assert.deepEqual(retry,sent);assert.equal((await bootstrap()).sessions.length,old+1);
 });
 await check("stale_and_unreadable_pending_recovery",async()=>{
   const before=await bootstrap(), key="medical-game.pending.v1";
   const wrong=before.database_id[0]==="a"?"b":"a";
   const other=wrong+before.database_id.slice(1);
   const body={command_id:crypto.randomUUID(),case_id:"Fixture-A",database_id:other};
   const raw=JSON.stringify({version:2,databaseId:other,path:"/api/start",body});
   await page.evaluate(({key,raw})=>sessionStorage.setItem(key,raw),{key,raw});
   await page.reload();
   const discard=page.locator("#retry-command");
   await page.getByRole("button",{name:"Discard saved request"}).waitFor();
   await page.screenshot({path:path.join(out,"stale-request.png"),fullPage:true});
   assert(await page.locator("#wait-1").isDisabled());
   assert.equal(await page.evaluate(key=>sessionStorage.getItem(key),key),raw);
   const rejected=await page.request.post(base+"/api/start",{headers:{origin:base,"x-local-request":before.csrf},data:body});
   assert.equal((await rejected.json()).status,"database_mismatch");
   assert.equal((await bootstrap()).sessions.length,before.sessions.length);
   await discard.click();
   assert.equal(await page.evaluate(key=>sessionStorage.getItem(key),key),null);
   await page.evaluate(key=>sessionStorage.setItem(key,"{broken"),key);
   await page.reload();
   await page.getByText("The saved request is unreadable.",{exact:false}).waitFor();
   assert(await page.locator("#wait-1").isDisabled());
   await page.locator("#retry-command").click();
   assert.equal(await page.evaluate(key=>sessionStorage.getItem(key),key),null);
   await page.waitForFunction(()=>!document.querySelector("#wait-1").disabled);
 });
 await check("learner_network_and_inspector_boundary",async()=>{
   const b=await bootstrap();assert.deepEqual(b.catalog.data.playable_case_ids,["Fixture-A"]);
   const serialized=JSON.stringify(b.projection);
   for(const key of ["snapshot_sha256","state_sha256","binding_sha256","raw_value","_private_case","reference_differential","supported_assertions"])assert(!serialized.includes(key),key);
   for(const p of ["/inspect_pulse.py","/api/inspector","/api/developer","/case-data/af-ecg-candidate-2026-11-22.json"])assert.equal((await page.request.get(base+p)).status(),404,p);
   await page.screenshot({path:path.join(out,"active.png"),fullPage:true});
 });
 await check("long_advance_and_render_responsive",async()=>{
   const b=await bootstrap();const begin=performance.now();
   const response=await page.request.post(base+"/api/action",{headers:{origin:base,"x-local-request":b.csrf},data:{database_id:b.database_id,playthrough_id:selected(),kind:"wait",payload:{duration_ms:900000},command_id:"stage4-long-"+Date.now(),expected_revision:b.projection.revision},timeout:130000});
   const result=await response.json();assert.equal(result.receipt.status,"committed");
   measurements.native_900s_http_seconds=(performance.now()-begin)/1000;
   const before=performance.now();await page.reload();await ready(900000);
   measurements.long_reopen_render_seconds=(performance.now()-before)/1000;
   assert.match(await page.locator("#monitor-status").innerText(),/900.000 s/);
   assert.match(await page.locator("#physiology-monitor").innerText(),/Earlier waveforms unavailable/);
   await page.screenshot({path:path.join(out,"long900.png"),fullPage:true});
 });
 await check("accessible_tree_and_live_regions",async()=>{
   const cdp=await context.newCDPSession(page);await cdp.send("Accessibility.enable");
   const {nodes}=await cdp.send("Accessibility.getFullAXTree");
   const exposed=nodes.filter(n=>!n.ignored).map(n=>({role:n.role?.value,name:n.name?.value,properties:n.properties?.filter(p=>["live","atomic"].includes(p.name))}));
   await fs.writeFile(path.join(out,"accessibility-tree.json"),JSON.stringify(exposed,null,2));
   const str=JSON.stringify(exposed);
   for(const label of ["Patient monitor","Heart rate","Respiratory rate","Systolic pressure","Diastolic pressure","Clinical time 900.000 s","PME device-style illustration","Earlier waveforms unavailable"])assert(str.includes(label),label);
   assert(!exposed.some(n=>n.role==="Canvas"));assert(await page.locator("#monitor-status").getAttribute("role")==="status");
   // Count changes at idle; no live-region waveform flood.
   const mutations=await page.evaluate(async()=>{let n=0;const observer=new MutationObserver(()=>n++);observer.observe(document.querySelector("#monitor-status"),{subtree:true,childList:true,characterData:true});await new Promise(r=>setTimeout(r,1500));observer.disconnect();return n;});assert.equal(mutations,0);
 });
 await check("narrow_320",async()=>{
   await page.setViewportSize({width:320,height:800});await page.screenshot({path:path.join(out,"320.png"),fullPage:true});
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
 });
 await check("csp_and_js",async()=>{assert.deepEqual(violations,[]);assert.deepEqual(errors,[]);});
}finally{await write();await context.close();}
process.exitCode=Object.values(results).every(x=>x==="PASS")?0:1;
