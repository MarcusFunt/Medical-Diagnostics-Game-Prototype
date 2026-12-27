/** Validate the public workspace projection before accepting or clearing a request.
 * This is a presentation/recovery guard; the server remains the clinical authority.
 */
const object = value => value !== null && typeof value === "object" && !Array.isArray(value);
const own = (value,key) => object(value) && Object.hasOwn(value,key);
const text = value => typeof value === "string" && value.trim().length > 0 && value.length <= 16000;
const string = value => typeof value === "string" && value.length <= 16000;
const time = value => Number.isSafeInteger(value) && value >= 0;
const finite = value => typeof value === "number" && Number.isFinite(value);
const checksum = value => typeof value === "string" && value.length === 64 && /^[a-f0-9]{64}$/.test(value);
const hidden = ["clinical_model","seed","pathologies","phenotype","_private_case","truth"];
const hiddenKeys = new Set(hidden);
// Known private field names must not occur in the public clinical subtree,
// irrespective of depth. Do not inspect ordinary patient text as markup or
// infer private truth from it. The server remains the real disclosure boundary.
function noPrivateClinicalKeys(root) {
  const pending=[root],seen=new Set();
  while(pending.length) {
    const value=pending.pop();
    if(value===null||typeof value!=="object"||seen.has(value))continue;
    seen.add(value);
    for(const key of Object.keys(value)) {
      if(hiddenKeys.has(key))return false;
      if(value[key]!==null&&typeof value[key]==="object")pending.push(value[key]);
    }
  }
  return true;
}
function check(condition,field) {
  if(!condition) throw Error("Invalid workspace projection: "+field+".");
}
function list(value,field,validate,key=null) {
  check(Array.isArray(value),field);
  const seen=new Set();
  for(const entry of value) {
    check(validate(entry),field);
    if(key!==null) {
      check(!seen.has(entry[key]),field+" duplicate");
      seen.add(entry[key]);
    }
  }
}
function vitals(value) {
  return object(value) && ["temperature_c","respiratory_rate","spo2_percent","heart_rate"].every(k=>finite(value[k]))
    && text(value.blood_pressure);
}
const labeled = entry => object(entry)&&text(entry.id)&&text(entry.label);
const measurement = entry => object(entry)&&text(entry.name)&&finite(entry.value)&&text(entry.unit)&&string(entry.reference);
const qualitative = entry => object(entry)&&text(entry.name)&&string(entry.value)&&string(entry.reference);
const strings = value => Array.isArray(value)&&value.every(string);

function evidenceBody(item) {
  const b=item.body;
  if(!object(b)) return false;
  if(own(b,"question")&&!string(b.question)||own(b,"answer")&&!string(b.answer)) return false;
  if(own(b,"findings")&&!strings(b.findings)||own(b,"notes")&&!strings(b.notes)) return false;
  if(own(b,"vitals")&&!vitals(b.vitals)) return false;
  if(own(b,"measurements")) {
    if(!Array.isArray(b.measurements)||!b.measurements.every(measurement)||
       new Set(b.measurements.map(m=>m.name)).size!==b.measurements.length) return false;
  }
  if(own(b,"qualitative")) {
    if(!Array.isArray(b.qualitative)||!b.qualitative.every(qualitative)||
       new Set(b.qualitative.map(m=>m.name)).size!==b.qualitative.length) return false;
  }
  if(own(b,"artifact")&&(!object(b.artifact)||!text(b.artifact.artifact_id)||!text(b.artifact.modality))) return false;
  if(own(b,"collection_context")) {
    const c=b.collection_context;
    if(!object(c)||c.kind!=="historical_chart"||
      (c.days_before_encounter!==null&&(!time(c.days_before_encounter)||c.days_before_encounter===0))||
      c.days_before_encounter===null&&own(b,"measurements")) return false;
  }
  if(item.kind==="interview") return string(b.question)&&string(b.answer);
  if(item.kind==="examination") return own(b,"findings")||own(b,"vitals");
  return ["findings","notes","measurements","qualitative","artifact"].some(k=>own(b,k));
}
function releasedEvidence(item,projection) {
  if(!object(item)||!text(item.id)||!text(item.label)||!["interview","examination","investigation"].includes(item.kind)
      ||!checksum(item.sha256)||!time(item.source_ms)||!time(item.at_ms)||item.source_ms>item.at_ms
      ||item.at_ms>projection.elapsed_ms||!evidenceBody(item)) return false;
  if(own(item,"acquisition")) {
    const a=item.acquisition;
    if(!object(a)||!text(a.acquisition_id)||!text(a.method)||a.source_ms!==item.source_ms||
       !time(a.source_revision)||a.source_revision>projection.revision) return false;
  }
  return true;
}
function debrief(value) {
  return object(value)&&text(value.rubric_version)&&strings(value.reference_diagnoses)&&strings(value.reference_explanation)
    && object(value.dimensions)&&Object.values(value.dimensions).every(d=>object(d)&&text(d.status))
    && Array.isArray(value.key_evidence)&&value.key_evidence.every(e=>object(e)&&text(e.item_id)&&text(e.observation)
      &&typeof e.cited==="boolean"&&strings(e.supports))
    &&object(value.uncertainty)&&Object.values(value.uncertainty).every(string)
    &&Array.isArray(value.sources)&&value.sources.every(s=>object(s)&&text(s.title)&&text(s.url));
}
function clinicalProjection(p) {
  const c=p.data.clinical;
  check(object(c)&&object(c.presentation),"clinical presentation");
  check(!hidden.some(k=>own(p.data,k)||own(c,k)||own(c.presentation,k)),"private clinical fields");
  check(noPrivateClinicalKeys(c),"nested private clinical fields");
  const presentation=c.presentation;
  check(time(presentation.age)&&presentation.age<=150&&text(presentation.sex)&&text(presentation.chief_complaint)
      &&text(presentation.setting)&&vitals(presentation.initial_vitals)&&vitals(c.current_vitals)
      &&(!own(presentation,"model_version")||text(presentation.model_version))
      &&(!own(presentation,"practice_version")||text(presentation.practice_version)),"clinical presentation");
  list(c.exams,"examinations",labeled,"id");
  list(c.investigations,"investigations",labeled,"id");
  list(c.diagnosis_catalog,"diagnosis catalog",labeled,"id");
  check(c.diagnosis_catalog.length>0,"empty diagnosis catalog");
  list(c.evidence,"released evidence",item=>releasedEvidence(item,p),"id");
  const investigations=new Map(c.investigations.map(x=>[x.id,x.label]));
  const evidence=new Map(c.evidence.map(x=>[x.id,x]));
  const linked=new Set();
  list(c.orders,"clinical orders",order=>{
    if(!object(order)||!text(order.order_id)||!investigations.has(order.test_id)||
      !["ordered","processing","released","closed_at_submission","unavailable","cancelled"].includes(order.status)||
      !time(order.ordered_at_ms)||!time(order.release_at_ms)||order.ordered_at_ms>p.elapsed_ms||
      order.release_at_ms<order.ordered_at_ms) return false;
    if(own(order,"cancel_available")&&(typeof order.cancel_available!=="boolean"||order.cancel_available&&
       (p.status!=="active"||order.status!=="ordered"||p.elapsed_ms>=order.ordered_at_ms+300000)))return false;
    if(order.status==="cancelled"){
      if(!time(order.cancelled_at_ms)||order.cancelled_at_ms<order.ordered_at_ms||order.cancelled_at_ms>=order.ordered_at_ms+300000||
         order.cancelled_at_ms>p.elapsed_ms||own(order,"evidence_id")||order.cancel_available===true)return false;
    }else if(own(order,"cancelled_at_ms"))return false;
    const hasCapture=own(order,"captured_at_ms")||own(order,"capture_kind");
    if(hasCapture&&(!time(order.captured_at_ms)||order.captured_at_ms!==order.ordered_at_ms+300000||
       order.captured_at_ms>p.elapsed_ms||order.captured_at_ms>order.release_at_ms||
       !["processing","released","closed_at_submission"].includes(order.status)||
       !["historical_chart","laboratory_sample","investigation_capture"].includes(order.capture_kind)))return false;
    if(order.status!=="released"&&own(order,"evidence_id"))return false;
    if(order.status==="released") {
      if(linked.has(order.evidence_id))return false;
      const item=evidence.get(order.evidence_id);
      if(!item||item.kind!=="investigation"||item.label!==investigations.get(order.test_id)||
         item.at_ms!==order.release_at_ms||hasCapture&&(item.source_ms!==order.captured_at_ms||
          (order.capture_kind==="historical_chart")!==(item.body.collection_context?.kind==="historical_chart"))) return false;
      linked.add(order.evidence_id);
    }
    return true;
  },"order_id");
  check(c.evidence.every(item=>item.kind!=="investigation"||linked.has(item.id)),"orphan released investigation");
  if(own(c,"unavailable_modalities")) list(c.unavailable_modalities,"unavailable modalities",
    item=>object(item)&&text(item.label)&&text(item.reason));
  if(own(p.data,"dialogue_history")) list(p.data.dialogue_history,"dialogue history",
    item=>object(item)&&string(item.question)&&string(item.answer)&&strings(item.fact_refs)&&
      typeof item.subjective_report==="boolean"&&time(item.at_ms)&&item.at_ms<=p.elapsed_ms);
  if(p.status==="encounter_complete") check(debrief(p.data.debrief),"clinical feedback");
}

export function assertWorkspaceProjection(state) {
  check(object(state)&&object(state.catalog?.data)&&Array.isArray(state.catalog.data.playable_case_ids)
      &&state.catalog.data.playable_case_ids.every(text)
      &&new Set(state.catalog.data.playable_case_ids).size===state.catalog.data.playable_case_ids.length,"catalog");
  if(own(state,"clinical_generation_routes")) list(state.clinical_generation_routes,"generation routes",
    e=>labeled(e)&&/^new-[a-z][a-z0-9-]{0,62}$/.test(e.id)&&["practice","focused"].includes(e.group)
      &&text(e.description)&&e.label.length<=240&&e.description.length<=240
      &&Object.keys(e).sort().join(",")==="description,group,id,label"
      &&!state.catalog.data.playable_case_ids.includes(e.id),"id");
  const cases=state.catalog.data.clinical_cases;
  if(cases!==undefined) list(cases,"clinical cases",e=>labeled(e)&&text(e.complaint),"id");
  list(state.sessions,"sessions",s=>object(s)&&text(s.playthrough_id)&&text(s.case_id)&&text(s.status)&&time(s.elapsed_ms),"playthrough_id");
  const p=state.projection;
  if(p===null||p===undefined) return;
  check(object(p)&&text(p.target_id)&&time(p.revision)&&time(p.elapsed_ms)&&text(p.status)&&object(p.data),"encounter");
  const selected=state.sessions.find(s=>s.playthrough_id===p.target_id);
  if(selected&&own(p.data,"case_id")) check(p.data.case_id===selected.case_id,"encounter identity");
  if(["restore_blocked","unsupported_model_version"].includes(p.status)) {
    check(p.data.continuation_status===p.status&&!own(p.data,"clinical"),"blocked encounter");
    return;
  }
  const knownClinical=(cases||[]).some(c=>c.id===(selected?.case_id||p.data.case_id));
  if(knownClinical||own(p.data,"clinical")) {
    check(["active","encounter_complete"].includes(p.status),"clinical status");
    clinicalProjection(p);
  }
}
