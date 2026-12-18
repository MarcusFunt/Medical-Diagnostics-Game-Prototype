import { createRequire } from 'node:module';
const {chromium}=createRequire(process.env.PME_PACKAGE_JSON)('@playwright/test');
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
const base=process.env.GAME_TEST_ORIGIN||'http://127.0.0.1:8797', out=process.env.PME_TEST_OUT;
const browser=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true});
const page=await browser.newPage({viewport:{width:1440,height:1050}});
const errors=[],violations=[],results={};
page.on('pageerror',e=>errors.push(e.message));
page.on('console',m=>{if(m.type()==='error')errors.push(m.text());});
await page.exposeFunction('__recordCsp',v=>violations.push(v));
await page.addInitScript(()=>{
  document.addEventListener('securitypolicyviolation',e=>window.__recordCsp({directive:e.violatedDirective,blocked:e.blockedURI}));
  let lib;
  Object.defineProperty(window,'PatientMonitor',{configurable:true,get:()=>lib,set:value=>{
    lib={...value,mountMonitor:(...args)=>{const h=value.mountMonitor(...args);window.__testMonitor=h;return h;}};
  }});
});
async function check(name,fn){try{await fn();results[name]='PASS';}catch(e){results[name]='FAIL: '+e.message;console.error(name,e.message);}await fs.writeFile(out+'/results.json',JSON.stringify({results,errors,violations},null,2));}
async function committedMonitor(){
  const play=new URL(page.url()).searchParams.get('play');
  const response=await page.request.get(base+'/api/bootstrap?play='+encodeURIComponent(play||''));
  const projection=(await response.json()).projection;
  assert(projection?.data?.monitor,'committed monitor packet required');
  const source=projection.data.monitor.source_time_ms;
  await page.locator('#physiology-monitor[data-monitor-state="ready"][data-revision="'+projection.revision+
    '"][data-source-ms="'+source+'"][aria-busy="false"]').waitFor({timeout:30000});
  return page.evaluate(async()=> (await window.__testMonitor.snapshot()).tick);
}
try{
 await page.goto(base);
 await check('local_bundle_and_csp',async()=>{
   const r=await page.request.get(base+'/patient-monitor.iife.js');assert.equal(r.status(),200);
   assert(!r.headers()['content-security-policy'].includes('unsafe-inline'));
   assert.equal((await page.request.get(base+'/patient-monitor.iife.js.map')).status(),404);
 });
 await check('start_and_initial_render',async()=>{
   await page.getByRole('button',{name:'Start a new play of Fixture-A'}).click();
   await page.locator('#physiology-monitor[data-monitor-state="ready"]').waitFor({timeout:30000});
   assert.equal(await page.locator('#pulse-values dd').count(),4);
   assert.match(await page.locator('#pulse-values').innerText(),/72\.05 beats\/min/);
   assert.equal(await page.locator('#pme-screen canvas').count(),1);
   const canvas=await page.locator('#pme-screen canvas').boundingBox();assert(canvas.width>200&&canvas.height>100);
   assert.match(await page.locator('#pme-measurements').innerText(),/PME device-style/);
   assert.equal(await page.locator('#pme-screen .pme-tile').count(),2);
   const tiles=await page.locator('#pme-screen .pme-tile').allInnerTexts();
   const alt=await page.locator('#pme-measurements').innerText();
   const hr=tiles[0].match(/\b(\d+)\s*$/)?.[1];
   assert(hr,JSON.stringify(tiles));
   assert(alt.includes('HR '+hr+' bpm'),JSON.stringify({tiles,alt}));
   const rr=tiles[1].match(/\b(\d+)\s*$/)?.[1];
   assert(alt.includes('RR '+(rr||'Unavailable')+' breaths/min'),JSON.stringify({tiles,alt}));

   await page.screenshot({path:out+'/initial.png',fullPage:true});
 });
 const original=page.url();
 await check('headless_target_boundary',async()=>{
   const v=await page.evaluate(()=>{
     const e=PatientMonitor.createEngine({mode:'manual',seed:7,patient:{baseline:{hr:70,sbp:115,dbp:75,rr:12}}});
     const before=e.snapshot(),results=['hr','rr','sbp','dbp'].map((variable,i)=>e.dispatch({id:'t'+i,issuedBy:'test',type:'setTarget',variable,value:[90,18,120,80][i]}));
     const queued=e.snapshot(); e.step(1); const after=e.snapshot();
     return {beforeTick:before.tick,queuedTick:queued.tick,afterTick:after.tick,results,queueBefore:queued.state.queue?.length,queueAfter:after.state.queue?.length};
   });
   assert.equal(v.beforeTick,0);assert.equal(v.queuedTick,0);assert.equal(v.afterTick,1);
   assert(v.results.every(x=>x.accepted&&x.tick===1));
   assert.equal(v.queueBefore,4);assert.equal(v.queueAfter,0);
 });
 await check('idle_frozen',async()=>{
   const before=await page.locator('#monitor-status').innerText();
   const tick=await committedMonitor();
   await page.waitForTimeout(1500);
   assert.equal(await page.locator('#monitor-status').innerText(),before);
   assert.equal(await page.evaluate(async()=> (await window.__testMonitor.snapshot()).tick),tick);
   const state=await page.request.get(base+'/api/bootstrap?play='+new URL(original).searchParams.get('play'));
   assert.equal((await state.json()).projection.elapsed_ms,0);
 });
 await check('committed_wait_and_release',async()=>{
   await page.locator('#order-t').click();
   await page.waitForFunction(()=>document.querySelector('#orders').textContent.includes('T'));
   const tick=await committedMonitor();
   await page.locator('#wait-1').click();
   await page.locator('#physiology-monitor[data-source-ms="1000"][data-monitor-state="ready"]').waitFor({timeout:30000});
   assert.equal(await page.evaluate(async()=> (await window.__testMonitor.snapshot()).tick),tick+50);
   await page.locator('#wait-9').click();
   await page.locator('#physiology-monitor[data-source-ms="9000"][data-monitor-state="ready"]').waitFor({timeout:30000});
   await page.getByRole('button',{name:/Inspect.*T/i}).click();
   await page.locator('#artifact').waitFor({state:'visible'});
   await page.waitForFunction(()=>document.querySelector('#notice').textContent.includes('Saved: open artifact') &&
     document.querySelector('#physiology-monitor').getAttribute('aria-busy')==='false' &&
     sessionStorage.getItem('medical-game.pending.v1')===null,{},{timeout:30000});
   assert.match(await page.locator('#sessions .active small').innerText(),/9\.0 s/);
   assert.match(await page.locator('#sessions .active button').getAttribute('aria-label'),/9\.0 s/);
   await page.screenshot({path:out+'/nine-seconds.png',fullPage:true});
 });
 await check('reload_and_switch',async()=>{
   await page.reload();
   await page.locator('#physiology-monitor[data-source-ms="9000"][data-monitor-state="ready"]').waitFor({timeout:30000});
   await page.getByRole('button',{name:'Start a new play of Fixture-A'}).click();
   await page.locator('#physiology-monitor[data-source-ms="0"][data-monitor-state="ready"]').waitFor({timeout:30000});
   assert.notEqual(page.url(),original);
   await page.goto(original);
   await page.locator('#physiology-monitor[data-source-ms="9000"][data-monitor-state="ready"]').waitFor({timeout:30000});
 });
 await check('narrow_viewport',async()=>{
   await page.setViewportSize({width:430,height:900});
   await page.screenshot({path:out+'/narrow.png',fullPage:true});
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
 });
 await check('bundle_failure_keeps_committed_values',async()=>{
   await page.route('**/patient-monitor.iife.js',r=>r.abort());
   await page.reload();
   await page.waitForFunction(()=>document.querySelectorAll('#pulse-values dd').length===4 && document.querySelector('#physiology-monitor').dataset.monitorState==='unavailable',{},{timeout:30000});
   assert.equal(await page.locator('#pulse-values dd').count(),4);
   assert.match(await page.locator('#pme-measurements').innerText(),/unavailable/);
   assert.equal(await page.locator('#clock').innerText(),'t = 9.0 s');
   await page.unroute('**/patient-monitor.iife.js');
 });

 await check('strict_csp',async()=>assert.equal(violations.length,0,JSON.stringify(violations)));
}finally{await fs.writeFile(out+'/results.json',JSON.stringify({results,errors,violations},null,2));await browser.close();}
process.exitCode=Object.values(results).every(v=>v==='PASS')?0:1;
