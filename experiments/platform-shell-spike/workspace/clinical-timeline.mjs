/** Read-only chronology of the public, recorded clinical encounter.
 * Order estimates do not become factual collection or release events. */
const time = value => Number.isSafeInteger(value) && value>=0;
const text = value => typeof value==="string" && value.trim().length>0;
const object = value => value!==null && typeof value==="object" && !Array.isArray(value);
const rank={release:0,collection:1,chart_review:2,capture:2,cancellation:3,order:4,examination:5,interview:6};
const statuses=new Set(["ordered","processing","released","closed_at_submission","unavailable","cancelled"]);
const unique=(rows,key)=>{
  const counts=new Map();for(const row of rows)if(object(row)&&text(row[key]))counts.set(row[key],(counts.get(row[key])||0)+1);
  return rows.filter(row=>object(row)&&text(row[key])&&counts.get(row[key])===1);
};

export function timelineEntries(clinical, elapsedMs) {
  if(!object(clinical)||!time(elapsedMs))return [];
  const rows=[], capturedEvidence=new Set();
  const evidence=unique(Array.isArray(clinical.evidence)?clinical.evidence:[],"id").filter(e=>
    text(e.label)&&time(e.source_ms)&&time(e.at_ms)&&e.source_ms<=e.at_ms&&e.at_ms<=elapsedMs&&
    ["interview","examination","investigation"].includes(e.kind));
  const byId=new Map(evidence.map(e=>[e.id,e]));
  const labels=new Map(unique(Array.isArray(clinical.investigations)?clinical.investigations:[],"id").filter(x=>text(x.label)).map(x=>[x.id,x.label]));
  for(const order of unique(Array.isArray(clinical.orders)?clinical.orders:[],"order_id")) {
    if(!text(order.test_id)||!statuses.has(order.status)||!time(order.ordered_at_ms)||!time(order.release_at_ms)||
       order.ordered_at_ms>elapsedMs||order.release_at_ms<order.ordered_at_ms)continue;
    const result=byId.get(order.evidence_id);
    // Never claim an observed release when an inconsistent projection lacks it.
    const status=order.status==="released"&&(!result||result.kind!=="investigation"||result.at_ms!==order.release_at_ms||result.label!==labels.get(order.test_id))?"unverified":order.status;
    if(status==="cancelled"&&(!time(order.cancelled_at_ms)||order.cancelled_at_ms<order.ordered_at_ms||order.cancelled_at_ms>=order.ordered_at_ms+300000||order.cancelled_at_ms>elapsedMs||order.evidence_id!==undefined))continue;
    const label=labels.get(order.test_id)||order.test_id;
    rows.push({id:`order:${order.order_id}`,kind:"order",atMs:order.ordered_at_ms,label,status,
      ...(["ordered","processing"].includes(status)?{expectedAtMs:order.release_at_ms}:{})});
    if(status==="cancelled")rows.push({id:`cancellation:${order.order_id}`,kind:"cancellation",atMs:order.cancelled_at_ms,label});
    const captureKinds={historical_chart:"chart_review",laboratory_sample:"collection",investigation_capture:"capture"};
    const captureKind=typeof order.capture_kind==="string"&&Object.hasOwn(captureKinds,order.capture_kind)?captureKinds[order.capture_kind]:null;
    if(captureKind&&["processing","released","closed_at_submission"].includes(status)&&time(order.captured_at_ms)&&
       order.captured_at_ms===order.ordered_at_ms+300000&&order.captured_at_ms<=elapsedMs&&order.captured_at_ms<=order.release_at_ms&&
       (status!=="released"||result.source_ms===order.captured_at_ms)){
      const link=status==="released"?result.id:undefined;
      if(link)capturedEvidence.add(link);
      const days=link&&result.body?.collection_context?.days_before_encounter;
      rows.push({id:`capture:${order.order_id}`,kind:captureKind,atMs:order.captured_at_ms,label,
        ...(link?{evidenceId:link}:{status}),...(captureKind==="chart_review"&&time(days)?{historicalDaysBefore:days}:{})});
    }
  }
  for(const e of evidence){
    if(e.kind!=="investigation"){
      rows.push({id:`evidence:${e.id}`,kind:e.kind,atMs:e.at_ms,label:e.label,evidenceId:e.id,
        ...(e.kind==="interview"&&text(e.body?.question)?{preview:e.body.question}:{})});
      continue;
    }
    const historical=e.body?.collection_context?.kind==="historical_chart";
    if(e.source_ms<e.at_ms&&!capturedEvidence.has(e.id)){
      const days=e.body?.collection_context?.days_before_encounter;
      rows.push({id:`source:${e.id}`,kind:historical?"chart_review":"collection",atMs:e.source_ms,label:e.label,evidenceId:e.id,
        ...(historical&&time(days)?{historicalDaysBefore:days}:{})});
    }
    rows.push({id:`evidence:${e.id}`,kind:"release",atMs:e.at_ms,label:e.label,evidenceId:e.id,...(historical?{historical:true}:{})});
  }
  // Ordering ties is deterministic for presentation, not an assertion about
  // event sequencing at an identical displayed clinical time.
  return rows.sort((a,b)=>b.atMs-a.atMs||rank[a.kind]-rank[b.kind]||a.id.localeCompare(b.id));
}

export function timelineFilter(rows, category) {
  if(!Array.isArray(rows))return [];
  if(category==="all")return rows.slice();
  if(category==="investigation")return rows.filter(r=>["order","collection","chart_review","capture","release","cancellation"].includes(r.kind));
  if(category==="interview"||category==="examination")return rows.filter(r=>r.kind===category);
  return [];
}

/** Next scheduled report from the public pending queue, not promised evidence. */
export function nextRelease(orders,elapsedMs){
  if(!Array.isArray(orders)||!time(elapsedMs)||elapsedMs>2**31-1)return null;
  const valid=unique(orders,"order_id").filter(o=>["ordered","processing"].includes(o.status)&&
    time(o.ordered_at_ms)&&o.ordered_at_ms<=elapsedMs&&time(o.release_at_ms)&&o.release_at_ms>elapsedMs&&o.release_at_ms<=2**31-1);
  if(!valid.length)return null;
  const atMs=Math.min(...valid.map(o=>o.release_at_ms));
  return {atMs,durationMs:atMs-elapsedMs,count:valid.filter(o=>o.release_at_ms===atMs).length};
}

// All current authored model trajectories have a six-hour boundary.
// This is a common educational scope, not a family-identifying signal.
export const FICTIONAL_TRAJECTORY_HORIZON_MS=21600000;
export function trajectoryAtHorizon(elapsedMs) {
  return time(elapsedMs)&&elapsedMs>=FICTIONAL_TRAJECTORY_HORIZON_MS;
}
