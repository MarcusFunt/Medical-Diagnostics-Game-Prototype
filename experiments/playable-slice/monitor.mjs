// Disposable PME presentation. No clinical command, timer, or browser persistence.
const UNITS = {hr:"beats/min",sbp:"mmHg",dbp:"mmHg",rr:"breaths/min"};
const LABELS = {hr:"Heart rate",sbp:"Systolic pressure",dbp:"Diastolic pressure",rr:"Respiratory rate"};
const PREVIEW_TICKS=250, STEP_MS=20;
export function validateMonitor(projection) {
  const p=projection?.data?.monitor;
  if(!p || p.schema!=="monitor-packet/1" || p.playthrough_id!==projection.target_id ||
     p.revision!==projection.revision || p.clinical_time_ms!==projection.elapsed_ms ||
     p.status!=="engineering_only" || p.clinical_artifact!==false || p.clock_mode!=="event_driven" ||
     p.waveform_kind!=="PME_synthetic_from_targets" || !Number.isSafeInteger(p.clinical_time_ms) ||
     p.clinical_time_ms<0 || p.source_time_ms!==Math.floor(p.clinical_time_ms/STEP_MS)*STEP_MS ||
     !Array.isArray(p.signals) || p.signals.length!==4) return null;
  const targets={};
  for(const s of p.signals){
    if(!Object.hasOwn(UNITS,s.id)||Object.hasOwn(targets,s.id)||s.unit!==UNITS[s.id]||
       s.status!=="available"||s.display_permission!=="engineering_demo"||s.source_time_ms!==p.source_time_ms||
       !Number.isFinite(s.value)||s.value<0||s.value>1000) return null;
    targets[s.id]=s.value;
  }
  return {id:p.playthrough_id,revision:p.revision,clinicalMs:p.clinical_time_ms,
    sourceMs:p.source_time_ms,tick:p.source_time_ms/STEP_MS,remainder:p.clinical_time_ms%STEP_MS,targets,
    restoreBlocked:p.continuation_status==="restore_blocked"};
}
export function displayAction(previous,next) {
  if(!previous||previous.id!==next.id) return {kind:"preview",ticks:PREVIEW_TICKS};
  if(next.revision<previous.revision||next.sourceMs<previous.sourceMs||next.clinicalMs<previous.clinicalMs)return {kind:"stale",ticks:0};
  const same=Object.keys(UNITS).every(k=>previous.targets[k]===next.targets[k]);
  if(next.revision===previous.revision && (next.sourceMs!==previous.sourceMs||next.clinicalMs!==previous.clinicalMs||!same))return {kind:"stale",ticks:0};
  const ticks=next.tick-previous.tick;
  if(ticks===0)return same?{kind:"keep",ticks:0}:{kind:"preview",ticks:PREVIEW_TICKS};
  return ticks>PREVIEW_TICKS?{kind:"preview",ticks:PREVIEW_TICKS}:{kind:"advance",ticks};
}
let libraryPromise;
function loadLibrary(){
  if(globalThis.PatientMonitor)return Promise.resolve(globalThis.PatientMonitor);
  if(!libraryPromise)libraryPromise=new Promise((resolve,reject)=>{
    const script=document.createElement("script");
    script.src="/patient-monitor.iife.js";
    script.onload=()=>globalThis.PatientMonitor?resolve(globalThis.PatientMonitor):reject(Error("PME unavailable"));
    script.onerror=()=>reject(Error("PME unavailable"));
    document.head.append(script);
  }).catch(e=>{libraryPromise=null;throw e;});
  return libraryPromise;
}
const fmt=(n)=>Number.isFinite(n)?n.toFixed(2):"Unavailable";
const deviceFmt=(n)=>Number.isFinite(n)?String(Math.round(n)):"Unavailable";
export function createMonitorPanel({panel,screen,values,status,measurements,rendererStatus},load=loadLibrary){
  let handle=null,previous=null,desired=null,generation=0,chain=Promise.resolve(),observed={},unsubscribe=null;
  function destroy(){if(unsubscribe){unsubscribe();unsubscribe=null;}if(handle){handle.destroy();handle=null;}observed={};screen.replaceChildren();previous=null;}
  function hide(){screen.classList.add("monitor-pending");}
  function clearRendererStatus(){rendererStatus.textContent="";measurements.removeAttribute("aria-hidden");}
  function clearValues(){values.replaceChildren();clearRendererStatus();measurements.textContent="";}
  function sourceText(next){
    values.replaceChildren();
    for(const key of Object.keys(UNITS)){
      const item=document.createElement("div"),label=document.createElement("dt"),value=document.createElement("dd");
      label.textContent=LABELS[key];value.textContent=fmt(next.targets[key])+" "+UNITS[key];item.append(label,value);values.append(item);
    }
    status.textContent="Clinical time "+(next.clinicalMs/1000).toFixed(3)+" s; Pulse sample "+(next.sourceMs/1000).toFixed(3)+" s; remainder "+next.remainder+" ms. Paused between committed actions.";
  }
  async function apply(next,token){
    if(token!==generation)return;
    if(!next){destroy();return;}
    try{
      const action=displayAction(previous,next);
      if(action.kind==="stale")return;
      if(action.kind==="keep"&&handle){previous=next;panel.dataset.monitorState="ready";panel.dataset.revision=String(next.revision);panel.dataset.sourceMs=String(next.sourceMs);screen.classList.remove("monitor-pending");return;}
      const lib=await load();
      if(token!==generation)return;
      if(action.kind==="preview"||!handle){
        destroy();
        const host=document.createElement("div");host.className="monitor-host";screen.append(host);
        handle=lib.mountMonitor(host,{worker:"off",fps:30,engine:{mode:"manual",seed:7,
          patient:{baseline:next.targets,rhythm:{id:"sinus"},sensors:{ecg:"on",spo2:"off",nibp:"off",abp:"off",cvp:"off",pap:"off",co2:"off",temp:"off",pv:"off",icp:"off",pbto2:"off",urometer:"off"}}},
          lanes:["ecgII"],waves:["resp"],nibp:false,temp:false});
        unsubscribe=handle.on(e=>{if(e.type==="measurement")Object.assign(observed,e.values);});
        handle.pause();handle.disableSound();
        await handle.renderPath;
      }
      const h=handle;
      if(token!==generation)return;
      h.pause();
      {
        const initial=await h.snapshot();
        const commands=Object.keys(UNITS).map(key=>({id:"target-"+next.revision+"-"+key,issuedBy:"game-monitor",type:"setTarget",variable:key,value:next.targets[key]}));
        const accepted=await h.dispatchAll(commands);
        if(accepted.length!==4||accepted.some(a=>!a.accepted||a.tick!==initial.tick+1))throw Error("PME target rejected or misaligned");
        const ticks=action.kind==="preview"?PREVIEW_TICKS:action.ticks;
        for(let left=ticks;left>0;){
          if(token!==generation)return;
          const chunk=Math.min(50,left);left-=chunk;
          await h.advance(chunk,left===0);
        }
        h.pause();
        if(token!==generation)return;
        previous=next;
        const hr=observed?.hr?.flag==="invalid"?null:observed?.hr?.value,rr=observed?.rr?.flag==="invalid"?null:observed?.rr?.value;
        measurements.removeAttribute("aria-hidden");
        measurements.textContent="PME device-style illustration: HR "+deviceFmt(hr)+" bpm; RR "+deviceFmt(rr)+" breaths/min. Device filtering can differ from Pulse source readings.";
        screen.classList.remove("monitor-pending");
        panel.dataset.monitorState="ready";panel.dataset.revision=String(next.revision);panel.dataset.sourceMs=String(next.sourceMs);
      }
    }catch(e){
      if(token!==generation){destroy();return;}
      destroy();hide();panel.dataset.monitorState="unavailable";
      const message="PME visualization unavailable. Committed Pulse readings remain valid for this engineering fixture.";
      measurements.textContent=message;measurements.setAttribute("aria-hidden","true");rendererStatus.textContent=message;
    }finally{if(token!==generation)destroy();}
  }
  return {update(projection){
    const next=validateMonitor(projection);
    if(next?.restoreBlocked){
      desired=null;
      const token=++generation;
      sourceText(next);
      status.textContent="Physiology restoration blocked. These are historical committed readings; time cannot advance.";
      hide();measurements.textContent="Native runtime or checkpoint unavailable. No synthetic waveform shown.";
      panel.dataset.monitorState="restore_blocked";
      chain=chain.catch(()=>{}).then(()=>{if(token===generation)destroy();});
      return chain;
    }
    if(next && desired && next.id===desired.id && displayAction(desired,next).kind==="stale")return chain;
    const old=desired;desired=next;
    const token=++generation;
    if(!next){
      clearValues();hide();panel.dataset.monitorState="unavailable";
      status.textContent=projection?.data?.monitor?"Physiology continuation unavailable; no synthetic trace is shown.":"No Pulse-backed encounter selected. Start a new encounter using the Pulse demo.";
    }else{
      clearRendererStatus();
      sourceText(next);
      if(!old||old.id!==next.id||old.sourceMs!==next.sourceMs||panel.dataset.monitorState!=="ready"){hide();measurements.textContent="Updating synthetic illustration...";panel.dataset.monitorState="loading";}
    }
    chain=chain.catch(()=>{}).then(async()=>{
      if(token!==generation)return;
      if(!next||previous?.id!==next.id){destroy();}
      await apply(next,token);
    });
    return chain;
  },destroy(){++generation;desired=null;destroy();hide();clearValues();}};
}
