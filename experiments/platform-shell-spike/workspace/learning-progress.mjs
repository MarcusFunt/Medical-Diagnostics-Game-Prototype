/** Optional learning aggregate guard; malformed analytics never block game actions. */
export const PROGRESS_SCHEMA="clinical-learning-progress/1";
export const PROGRESS_STATUSES=Object.freeze({
  diagnostic_accuracy:["correct","appropriate_uncertainty","partial","incorrect","not_assessed"],
  evidence_binding:["supported","partial","insufficient","none_cited","not_assessed"],
  test_selection:["core_released","incomplete","not_assessed"],
});
const object=value=>value!==null&&typeof value==="object"&&!Array.isArray(value);
const count=value=>Number.isSafeInteger(value)&&value>=0;
const exact=(value,keys)=>object(value)&&Object.keys(value).sort().join("|")===[...keys].sort().join("|");
function metrics(value,grouped=false){
  if(!exact(value,["completed",...Object.keys(PROGRESS_STATUSES),...(grouped?["id"]:[])])||!count(value.completed))return false;
  return Object.entries(PROGRESS_STATUSES).every(([dimension,statuses])=>{
    const v=value[dimension];
    return exact(v,statuses)&&statuses.every(s=>count(v[s]))&&
      statuses.reduce((acc,s)=>acc+v[s],0)===value.completed;
  });
}
function grouped(rows,overall,pattern){
  if(!Array.isArray(rows)||rows.some(row=>!metrics(row,true)||typeof row.id!=="string"||!pattern.test(row.id)||row.completed===0)
     ||new Set(rows.map(row=>row.id)).size!==rows.length)return false;
  if(rows.reduce((acc,row)=>acc+row.completed,0)!==overall.completed)return false;
  return Object.entries(PROGRESS_STATUSES).every(([dimension,statuses])=>
    statuses.every(s=>rows.reduce((acc,row)=>acc+row[dimension][s],0)===overall[dimension][s]));
}
export function parseClinicalProgress(value){
  if(!exact(value,["schema","counts","overall","by_family","by_practice"])||value.schema!==PROGRESS_SCHEMA||
    !exact(value.counts,["active_clinical","restore_blocked","engineering"])||
    !Object.values(value.counts).every(count)||!metrics(value.overall)||
    !grouped(value.by_family,value.overall,/^(?:adult-[a-z][a-z0-9-]{0,60}-v\d{1,3}|unknown)$/)||
    !grouped(value.by_practice,value.overall,/^(?:mixed-practice\/\d{1,3}|focused|focused-judgment\/(?:adrenal|thyroid|nutrition)\/1)$/))return null;
  return value;
}

/** Geometry for a 100-unit SVG. No grade or score is inferred from counts. */
export function progressSegments(counts,total){
  if(!object(counts)||!count(total)||total===0)return [];
  const entries=Object.entries(counts);
  if(!entries.every(([key,n])=>Object.values(PROGRESS_STATUSES).some(statuses=>statuses.includes(key))&&count(n))||
    entries.reduce((sum,[,n])=>sum+n,0)!==total)return [];
  let cumulative=0;
  return entries.filter(([,n])=>n>0).map(([key,n])=>{
    const start=100*cumulative/total; cumulative+=n;
    return {key,start,width:100*cumulative/total-start};
  });
}
