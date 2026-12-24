/** Read-only comparison of released fictional observations. No inferred results. */
const validText = (value) => typeof value === "string" && value.trim().length > 0 && value.length <= 2048;
const validTime = (value) => Number.isSafeInteger(value) && value >= 0;
const validValue = (value) => typeof value === "number" && Number.isFinite(value) && Math.abs(value) <= 1e9;
const compare = (a,b) => a < b ? -1 : a > b ? 1 : 0;
const keyOf = (name,unit) => JSON.stringify([name,unit]);

/**
 * Return analyte groups within the current public projection only. Historical
 * records are not current samples. Exact unit strings stay distinct and
 * questionable/duplicate inputs are omitted rather than converted to zero.
 */
export function measurementHistory(evidence, elapsedMs) {
  if (!Array.isArray(evidence) || !validTime(elapsedMs)) return [];
  const counts = new Map();
  for (const e of evidence) {
    if (validText(e?.id)) counts.set(e.id,(counts.get(e.id)||0)+1);
  }
  const groups = new Map();
  for (const e of evidence) {
    if (!e || e.kind!=="investigation" || !validText(e.id) || counts.get(e.id)!==1 ||
        !validText(e.label) || !validTime(e.source_ms) || !validTime(e.at_ms) ||
        e.source_ms>e.at_ms || e.at_ms>elapsedMs || !Array.isArray(e.body?.measurements)) continue;
    const context=e.body.collection_context;
    const historical=context!=null;
    if (historical && (context.kind!=="historical_chart" ||
        !Number.isSafeInteger(context.days_before_encounter) || context.days_before_encounter<=0)) continue;
    const measurements=e.body.measurements;
    const names=new Set();
    if (measurements.some(m=>{
      if (!m || !validText(m.name) || !validText(m.unit) || !validValue(m.value) || names.has(m.name)) return true;
      names.add(m.name);return false;
    })) continue;
    for (const m of measurements) {
      // Explicit historical analyte mapping for the v10 prior-creatinine
      // report; don't infer arbitrary "prior" labels or unit conversions.
      if (historical && !(m.name==="Prior serum creatinine" && m.unit==="µmol/L")) continue;
      const name=historical?"Creatinine":m.name, key=keyOf(name,m.unit);
      if (!groups.has(key)) groups.set(key,{key,name,unit:m.unit,current:[],history:new Map()});
      const g=groups.get(key);
      const reference=validText(m.reference)?m.reference:"Not supplied";
      if (historical) {
        const daysBefore=context.days_before_encounter;
        const hkey=JSON.stringify([daysBefore,m.value,reference]);
        if (!g.history.has(hkey)) g.history.set(hkey,{daysBefore,value:m.value,reference,evidenceIds:[]});
        g.history.get(hkey).evidenceIds.push(e.id);
      } else {
        const method=validText(e.acquisition?.method)?e.acquisition.method:"Method not supplied";
        g.current.push({evidenceId:e.id,sourceMs:e.source_ms,recordedMs:e.at_ms,label:e.label,
                        value:m.value,reference,method});
      }
    }
  }
  return [...groups.values()].map(g=>{
    const current=g.current.sort((a,b)=>a.sourceMs-b.sourceMs || a.recordedMs-b.recordedMs || compare(a.evidenceId,b.evidenceId));
    const historical=[...g.history.values()].sort((a,b)=>b.daysBefore-a.daysBefore || a.value-b.value);
    for(const h of historical) h.evidenceIds.sort(compare);
    return {key:g.key,name:g.name,unit:g.unit,current,historical,
      distinctTimes:new Set(current.map(x=>x.sourceMs)).size,
      mixedMethods:new Set(current.map(x=>x.method)).size>1};
  }).filter(g=>g.current.length>0&&g.current.length+g.historical.length>=2)
    .sort((a,b)=>compare(a.name,b.name)||compare(a.unit,b.unit));
}

/** Unconnected sample points only, using actual encounter collection times. */
export function scatterGeometry(points) {
  if(!Array.isArray(points)||points.length<2||points.some(p=>!validTime(p?.sourceMs)||!validValue(p.value))) return null;
  const times=points.map(p=>p.sourceMs), values=points.map(p=>p.value);
  const startMs=Math.min(...times),endMs=Math.max(...times);
  if(startMs===endMs) return null;
  const low=Math.min(...values),high=Math.max(...values);
  const margin=high===low?Math.max(.1,Math.abs(low)*.05):(high-low)*.08;
  const minimum=low-margin,maximum=high+margin;
  const width=520,height=210,left=64,right=24,top=18,bottom=42;
  const plotted=points.map(p=>({...p,
    x:left+(p.sourceMs-startMs)/(endMs-startMs)*(width-left-right),
    y:top+(maximum-p.value)/(maximum-minimum)*(height-top-bottom)}));
  return {width,height,left,right,top,bottom,startMs,endMs,minimum,maximum,points:plotted};
}
