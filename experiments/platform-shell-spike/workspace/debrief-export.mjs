/** Local-only export of a completed fictional assessment. Copy explicit public
 * fields, never serialize the private state or an unreviewed clinical object. */
import { measurementHistory,defaultMeasurementPair,measurementChange } from "./measurement-history.mjs";
import { FICTIONAL_TRAJECTORY_HORIZON_MS,trajectoryAtHorizon } from "./clinical-timeline.mjs";
const object=v=>v!==null&&typeof v==='object'&&!Array.isArray(v);
const text=v=>typeof v==='string'&&v.trim()&&v.length<=16000;
const time=v=>Number.isSafeInteger(v)&&v>=0;
const finite=v=>typeof v==='number'&&Number.isFinite(v);
const strings=v=>Array.isArray(v)&&v.every(item=>typeof item==='string')?[...v]:[];
const requireValue=(ok,message)=>{if(!ok)throw Error('Study export unavailable: '+message);};
const takeStrings=(v,keys)=>Object.fromEntries(keys.filter(k=>object(v)&&typeof v[k]==='string').map(k=>[k,v[k]]));
const timeFields=(v,keys)=>Object.fromEntries(keys.filter(k=>object(v)&&time(v[k])).map(k=>[k,v[k]]));
function vitals(value){
 if(!object(value))return {};
 return {...Object.fromEntries(['temperature_c','respiratory_rate','spo2_percent','heart_rate'].filter(k=>finite(value[k])).map(k=>[k,value[k]])),...takeStrings(value,['blood_pressure'])};
}
function observation(item,cutoff,revision,cited){
 requireValue(object(item)&&text(item.id)&&text(item.label)&&['interview','examination','investigation'].includes(item.kind)&&
  time(item.source_ms)&&time(item.at_ms)&&item.source_ms<=item.at_ms&&item.at_ms<=cutoff&&/^[a-f0-9]{64}$/.test(item.sha256)&&object(item.body),'invalid released observation');
 const b=item.body,body=takeStrings(b,['question','answer']);
 for(const field of ['findings','notes'])if(Array.isArray(b[field]))body[field]=strings(b[field]);
 if(object(b.vitals))body.vitals=vitals(b.vitals);
 if(Array.isArray(b.measurements)){
  requireValue(b.measurements.every(m=>object(m)&&text(m.name)&&finite(m.value)&&text(m.unit)&&typeof m.reference==='string')&&new Set(b.measurements.map(m=>m.name)).size===b.measurements.length,'invalid measurement values');
  body.measurements=b.measurements.map(m=>({name:m.name,value:m.value,unit:m.unit,reference:m.reference}));
 }
 if(Array.isArray(b.qualitative)){
  requireValue(b.qualitative.every(m=>object(m)&&text(m.name)&&typeof m.value==='string'&&typeof m.reference==='string')&&new Set(b.qualitative.map(m=>m.name)).size===b.qualitative.length,'invalid qualitative result');
  body.qualitative=b.qualitative.map(m=>({name:m.name,value:m.value,reference:m.reference}));
 }
 if(object(b.artifact)&&text(b.artifact.artifact_id)&&text(b.artifact.modality))body.artifact=takeStrings(b.artifact,['artifact_id','modality']);
 if(b.collection_context!=null){
  const context=b.collection_context;
  requireValue(object(context)&&context.kind==='historical_chart'&&
    ((time(context.days_before_encounter)&&context.days_before_encounter>0)||
      (context.days_before_encounter===null&&!(body.measurements?.length))), 'invalid historical collection context');
  body.collection_context={kind:'historical_chart',days_before_encounter:context.days_before_encounter};
 }
 const result={id:item.id,label:item.label,kind:item.kind,cited:cited.has(item.id),source_ms:item.source_ms,at_ms:item.at_ms,sha256:item.sha256,body};
 if(item.acquisition!==undefined){const a=item.acquisition;requireValue(object(a)&&text(a.acquisition_id)&&text(a.method)&&a.source_ms===item.source_ms&&time(a.source_revision)&&a.source_revision<=revision,'invalid acquisition provenance');result.acquisition={acquisition_id:a.acquisition_id,method:a.method,source_ms:a.source_ms,source_revision:a.source_revision};}
 return result;
}
const summaryFields=['missed','outside_reference','unsupported','ranked','required','ordered','released','missing_released','supported_diagnoses','missing_diagnoses','cited_findings','missing_findings','available_supported_conclusions','missing_cited_core','missing_cited_examinations'];
const dimensionKeys=['diagnostic_accuracy','differential_quality','test_selection','evidence_binding','reasoning'];
function dimension(value){
 const result=takeStrings(value,['status','explanation','interpretation']);
 for(const name of summaryFields)if(Array.isArray(value?.[name]))result[name]=strings(value[name]);
 for(const name of ['cited_count','grounded_history_topics'])if(time(value?.[name]))result[name]=value[name];
 if(typeof value?.deferred==='boolean')result.deferred=value.deferred;
 return result;
}
function publicSource(source){
 if(!object(source)||!text(source.title)||!text(source.url))return null;
 try{const url=new URL(source.url);return url.protocol==='https:'&&!url.username&&!url.password?{title:source.title,url:url.href}:null;}catch{return null;}
}
export function studyExport(projection){
 const p=projection,d=p?.data,c=d?.clinical,sub=d?.submission,feedback=d?.debrief;
 requireValue(p?.status==='encounter_complete'&&text(p.target_id)&&time(p.revision)&&time(p.elapsed_ms)&&object(c)&&object(c.presentation)&&object(sub)&&object(feedback),'only a completed clinical case may be exported');
 requireValue(time(sub.submitted_at_ms)&&time(sub.evidence_cutoff_ms)&&sub.evidence_cutoff_ms===sub.submitted_at_ms&&sub.submitted_at_ms<=p.elapsed_ms,'missing immutable submission cutoff');
 requireValue(Array.isArray(sub.cited_evidence_ids)&&sub.cited_evidence_ids.every(text)&&sub.cited_evidence_ids.length<=64&&new Set(sub.cited_evidence_ids).size===sub.cited_evidence_ids.length&&text(sub.leading_diagnosis)&&Array.isArray(sub.differential)&&Array.isArray(sub.concurrent_diagnoses),'invalid saved submission');
 requireValue(Array.isArray(c.evidence)&&Array.isArray(c.orders)&&Array.isArray(c.diagnosis_catalog)&&Array.isArray(c.investigations)&&text(feedback.rubric_version),'incomplete clinical record');
 const cited=new Set(sub.cited_evidence_ids),evidence=c.evidence.map(e=>observation(e,sub.evidence_cutoff_ms,p.revision,cited)),ids=new Set(evidence.map(e=>e.id));
 requireValue(ids.size===evidence.length&&[...cited].every(id=>ids.has(id)),'missing or duplicate evidence citation');
 const byId=new Map(evidence.map(e=>[e.id,e]));
 requireValue(Array.isArray(feedback.key_evidence)&&new Set(feedback.key_evidence.map(e=>e?.item_id)).size===feedback.key_evidence.length&&
  feedback.key_evidence.every(e=>object(e)&&ids.has(e.item_id)&&e.cited===cited.has(e.item_id)), 'inconsistent feedback citation binding');
 for(const entries of [c.diagnosis_catalog,c.investigations])requireValue(entries.every(e=>object(e)&&text(e.id)&&text(e.label))&&new Set(entries.map(e=>e.id)).size===entries.length,'invalid or duplicate catalog identity');
 const diagnoses=new Map(c.diagnosis_catalog.filter(e=>object(e)&&text(e.id)&&text(e.label)).map(e=>[e.id,e.label]));
 const tests=new Map(c.investigations.filter(e=>object(e)&&text(e.id)&&text(e.label)).map(e=>[e.id,e.label]));
 const label=id=>diagnoses.get(id)||id;
 const orders=c.orders.map(o=>{
  requireValue(object(o)&&text(o.order_id)&&tests.has(o.test_id)&&['released','closed_at_submission','unavailable','cancelled'].includes(o.status)&&time(o.ordered_at_ms)&&time(o.release_at_ms)&&o.ordered_at_ms<=sub.evidence_cutoff_ms&&o.release_at_ms>=o.ordered_at_ms,'invalid investigation order');
  const hasCapture=Object.hasOwn(o,'captured_at_ms')||Object.hasOwn(o,'capture_kind');
  if(hasCapture)requireValue(time(o.captured_at_ms)&&o.captured_at_ms===o.ordered_at_ms+300000&&o.captured_at_ms<=sub.evidence_cutoff_ms&&o.captured_at_ms<=o.release_at_ms&&['released','closed_at_submission'].includes(o.status)&&['laboratory_sample','historical_chart','investigation_capture'].includes(o.capture_kind),'invalid capture timing');
  if(o.status==='released'){const item=byId.get(o.evidence_id);requireValue(item&&item.kind==='investigation'&&item.label===tests.get(o.test_id)&&item.at_ms===o.release_at_ms&&(!hasCapture||item.source_ms===o.captured_at_ms),'missing or incompatible released investigation observation');}
  else requireValue(o.evidence_id===undefined,'unreleased order has an evidence link');
  if(o.status==='cancelled')requireValue(time(o.cancelled_at_ms)&&o.cancelled_at_ms>=o.ordered_at_ms&&o.cancelled_at_ms<o.ordered_at_ms+300000&&o.cancelled_at_ms<=sub.evidence_cutoff_ms&&!hasCapture,'invalid cancellation timing');
  else requireValue(o.cancelled_at_ms===undefined,'unexpected cancellation timestamp');
  return {order_id:o.order_id,test_id:o.test_id,label:tests.get(o.test_id),status:o.status,...timeFields(o,['ordered_at_ms','release_at_ms','captured_at_ms','cancelled_at_ms']),...takeStrings(o,['evidence_id','capture_kind'])};
 });
 requireValue(new Set(orders.map(o=>o.order_id)).size===orders.length,'duplicate investigation order');
 const released=orders.filter(o=>o.status==='released').map(o=>o.evidence_id);
 const linked=new Set(released);
 requireValue(linked.size===released.length&&evidence.filter(e=>e.kind==='investigation').every(e=>linked.has(e.id)),'duplicate or unlinked released investigation evidence');
 const sampleChanges=[];
 const endpoint=p=>({evidence_id:p.evidenceId,acquisition_id:p.acquisitionId,source_ms:p.sourceMs,value:p.value});
 for(const group of measurementHistory(evidence,sub.evidence_cutoff_ms)){
  const pair=defaultMeasurementPair(group),change=measurementChange(group,pair.baselineId,pair.followupId);
  if(change.status!=='comparable')continue;
  sampleChanges.push({name:group.name,unit:change.unit,panel:change.baseline.label,method:change.baseline.method,
    baseline:endpoint(change.baseline),followup:endpoint(change.followup),elapsed_ms:change.elapsedMs,
    absolute_delta:change.absoluteDelta,percent_delta:change.percentDelta,
    followup_at_or_beyond_horizon:trajectoryAtHorizon(change.followup.sourceMs)});
 }
 const presented=c.presentation;
 const clinical={...takeStrings(presented,['sex','chief_complaint','setting','model_version','practice_version']),...(time(presented.age)?{age:presented.age}:{}),initial_vitals:vitals(presented.initial_vitals),current_vitals:vitals(c.current_vitals)};
 const dimensionObjects=Object.fromEntries(dimensionKeys.filter(key=>object(feedback.dimensions?.[key])).map(key=>[key,dimension(feedback.dimensions[key])]));
 const result={schema:'fictional-clinical-study-export/1',disclaimer:'Fictional educational simulation, not a medical record or clinical advice. Authored observations and rubric are not clinically validated.',
  encounter:{id:p.target_id,case_id:typeof d.case_id==='string'?d.case_id:'',revision:p.revision,elapsed_ms:p.elapsed_ms,submitted_at_ms:sub.submitted_at_ms},clinical,
  submission:{leading_diagnosis:sub.leading_diagnosis,leading_label:label(sub.leading_diagnosis),concurrent_diagnoses:strings(sub.concurrent_diagnoses),concurrent_labels:strings(sub.concurrent_diagnoses).map(label),differential:strings(sub.differential),differential_labels:strings(sub.differential).map(label),reasoning:typeof sub.reasoning==='string'?sub.reasoning:'',cited_evidence_ids:[...cited]},
  trajectory_scope:{schema:"authored-trajectory-scope/1",horizon_ms:FICTIONAL_TRAJECTORY_HORIZON_MS,submission_at_or_beyond_horizon:trajectoryAtHorizon(sub.submitted_at_ms)},sample_changes:sampleChanges,
  evidence,orders,feedback:{rubric_version:feedback.rubric_version,reference_diagnoses:strings(feedback.reference_diagnoses),reference_labels:strings(feedback.reference_diagnoses).map(label),reference_explanation:strings(feedback.reference_explanation),dimensions:dimensionObjects,uncertainty:takeStrings(feedback.uncertainty,['scope','cause','interpretation','measurement','limitations']),sources:(Array.isArray(feedback.sources)?feedback.sources:[]).map(publicSource).filter(Boolean)}};
 return result;
}
// Markdown is intentionally plain and escapes learner-authored text, preventing
// uploaded notes or model text from being interpreted as HTML or link markup.
const escape=value=>String(value??'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/[\\`*_{}\[\]()#+.!|]/g,'\\$&');
const line=value=>escape(value).replace(/\r?\n/g,' ');
const quote=value=>escape(value).split(/\r?\n/).map(x=>'> '+x).join('\n');
const heading=value=>value.replaceAll('_',' ');
export function studyMarkdown(report){
 requireValue(report?.schema==='fictional-clinical-study-export/1','unknown report schema');
 const sections=['# Fictional clinical study summary','',report.disclaimer,'',`- Encounter: ${line(report.encounter.id)}; revision ${report.encounter.revision}`,
  `- Submission time: ${report.encounter.submitted_at_ms} ms (fictional elapsed time)`,`- Rubric: ${line(report.feedback.rubric_version)}`,'','## Presentation',
  `${report.clinical.age??'Unspecified'} years, ${line(report.clinical.sex||'unspecified')}; ${line(report.clinical.setting||'')}.`,line(report.clinical.chief_complaint||''),'',
  '### Initial observations',...Object.entries(report.clinical.initial_vitals).map(([k,v])=>`- ${line(heading(k))}: ${line(v)}`),'',
  '### Final observations',...Object.entries(report.clinical.current_vitals).map(([k,v])=>`- ${line(heading(k))}: ${line(v)}`),'',
  '## My submitted reasoning',`- Leading: ${line(report.submission.leading_label)}`,`- Concurrent: ${line(report.submission.concurrent_labels.join(', ')||'None')}`,`- Ranked differential: ${line(report.submission.differential_labels.join(', '))}`,'',quote(report.submission.reasoning||'No written reasoning recorded.'),'',
  '## Reference and feedback',`- Reference: ${line(report.feedback.reference_labels.join(', ')||'Not available')}`];
 for(const p of report.feedback.reference_explanation)sections.push(line(p),'');
 for(const [key,value] of Object.entries(report.feedback.dimensions)){
   sections.push(`### ${line(heading(key))}`,`- Status: ${line(value.status==='correct'?'Reference match':value.status==='incorrect'?'Different from reference':heading(value.status||'not assessed'))}`);
   for(const [k,v] of Object.entries(value))if(k!=='status'&&v!==undefined&&(!Array.isArray(v)||v.length))sections.push(`- ${line(heading(k))}: ${line(Array.isArray(v)?v.join('; '):v)}`);
 }
 sections.push('','## Released observations at submission');
 for(const e of report.evidence){
   sections.push('',`### ${line(e.label)} — ${e.cited?'Cited':'Not cited'}`,`- Evidence ID: ${line(e.id)}`,`- Source time: ${e.source_ms} ms; recorded/released: ${e.at_ms} ms`,`- Reported SHA-256: ${line(e.sha256)}`);
   if(e.acquisition)sections.push(`- Acquisition: ${line(e.acquisition.acquisition_id)}; ${line(e.acquisition.method)}`);
   if(e.body.collection_context)sections.push(`- Historical chart: ${e.body.collection_context.days_before_encounter??'no prior age available'} days before encounter (where available).`);
   if(e.body.question!==undefined)sections.push('',`Question: ${line(e.body.question)}`);if(e.body.answer!==undefined)sections.push(`Patient report: ${line(e.body.answer)}`);
   for(const f of e.body.findings||[])sections.push(`- ${line(f)}`);
   for(const [k,v] of Object.entries(e.body.vitals||{}))sections.push(`- ${line(heading(k))}: ${line(v)}`);
   for(const m of [...(e.body.measurements||[]),...(e.body.qualitative||[])])sections.push(`- ${line(m.name)}: ${line(m.value)} ${line(m.unit||'')} (reference: ${line(m.reference)})`);
   if(e.body.artifact)sections.push(`- Artifact reference: ${line(e.body.artifact.artifact_id)} (${line(e.body.artifact.modality)}); binary signal not embedded.`);
   for(const note of e.body.notes||[])sections.push(`- ${line(note)}`);
 }
 sections.push('','## Investigation orders');for(const o of report.orders)sections.push(`- ${line(o.label)}: ${line(heading(o.status))}; ordered ${o.ordered_at_ms} ms; expected ${o.release_at_ms} ms${time(o.captured_at_ms)?`; actual capture ${o.captured_at_ms} ms`:''}${time(o.cancelled_at_ms)?`; cancelled ${o.cancelled_at_ms} ms`:''}`);
 if(report.trajectory_scope?.schema==='authored-trajectory-scope/1'){
  sections.push('','## Fictional model time scope','- Current authored trajectories hold at the six-hour authored model boundary. Later observed variation does not establish further progression.');
  if(report.trajectory_scope.submission_at_or_beyond_horizon===true)sections.push('- Submission occurred at or beyond this boundary.');
 }
 if(Array.isArray(report.sample_changes)&&report.sample_changes.length){
  sections.push('','## Observed sample changes','Earliest and latest unambiguous comparable current samples only. Each is a descriptive difference, not clinical significance.');
  for(const c of report.sample_changes){
   sections.push(`- ${line(c.name)} (${line(c.unit)}): ${line(c.baseline.value)} to ${line(c.followup.value)}; change ${line(Number(c.absolute_delta.toPrecision(6)))}${c.percent_delta===null?'':` (${line(Number(c.percent_delta.toPrecision(3)))}%)`}; collection gap ${c.elapsed_ms} ms; evidence ${line(c.baseline.evidence_id)} to ${line(c.followup.evidence_id)}; ${line(c.panel)} / ${line(c.method)}${c.followup_at_or_beyond_horizon?'; follow-up at or beyond authored horizon':''}.`);
  }
 }
 sections.push('','## Limitations');for(const v of Object.values(report.feedback.uncertainty))sections.push(`- ${line(v)}`);
 sections.push('','## Reference sources');for(const src of report.feedback.sources)sections.push(`- ${line(src.title)}: ${src.url}`);
 return sections.join('\n')+'\n';
}
