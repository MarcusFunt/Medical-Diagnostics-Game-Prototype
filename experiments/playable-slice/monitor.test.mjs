import test from "node:test";
import assert from "node:assert/strict";
import { validateMonitor, displayAction } from "./monitor.mjs";
const units={hr:"beats/min",sbp:"mmHg",dbp:"mmHg",rr:"breaths/min"};
function project(ms=0,revision=0,id="demo"){
  const source=Math.floor(ms/20)*20;
  return {target_id:id,revision,elapsed_ms:ms,data:{monitor:{schema:"monitor-packet/1",playthrough_id:id,revision,
    clinical_time_ms:ms,source_time_ms:source,status:"engineering_only",clinical_artifact:false,clock_mode:"event_driven",
    waveform_kind:"PME_synthetic_from_targets",signals:Object.entries(units).map(([id,unit],i)=>({id,unit,value:[72,114,73,12][i],
      source_time_ms:source,status:"available",display_permission:"engineering_demo"}))}}};
}
test("only authorized, current, unit-correct signals enter PME",()=>{
  const p=project();assert.deepEqual(validateMonitor(p).targets,{hr:72,sbp:114,dbp:73,rr:12});
  for(const mutate of [m=>m.signals[0].unit="mmHg",m=>m.signals[0].value=NaN,m=>m.signals[0].status="unavailable",
    m=>m.signals[0].display_permission="trusted_only",m=>m.signals[1].id="hr",m=>m.signals[0].id="spo2",
    m=>m.source_time_ms=20,m=>m.revision=4,m=>m.playthrough_id="other",m=>m.signals.pop()]){
    const p=project();mutate(p.data.monitor);assert.equal(validateMonitor(p),null);
  }
});
test("19+1 ms is exactly one display tick; replay and stale packets do not advance",()=>{
  const a=validateMonitor(project()),b=validateMonitor(project(19,1)),c=validateMonitor(project(20,2));
  assert.deepEqual(displayAction(a,b),{kind:"keep",ticks:0});
  assert.deepEqual(displayAction(b,c),{kind:"advance",ticks:1});
  assert.deepEqual(displayAction(c,c),{kind:"keep",ticks:0});
  assert.equal(displayAction(c,b).kind,"stale");
  assert.equal(displayAction(c,validateMonitor(project(40,2))).kind,"stale");
});
test("reload, encounter switching and long gaps use bounded illustrative previews",()=>{
  const a=validateMonitor(project(9000,3)),b=validateMonitor(project(0,0,"another"));
  assert.deepEqual(displayAction(null,a),{kind:"preview",ticks:250});
  assert.deepEqual(displayAction(a,b),{kind:"preview",ticks:250});
  assert.deepEqual(displayAction(a,validateMonitor(project(909000,4))),{kind:"preview",ticks:250});
});
