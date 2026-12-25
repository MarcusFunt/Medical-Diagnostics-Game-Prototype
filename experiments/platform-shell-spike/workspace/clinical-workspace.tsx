import React from "react";
import type { ClinicalEvidence, ClinicalVitals, Projection } from "./client.mjs";
import { WorkspaceClient } from "./client.mjs";
import { measurementHistory, scatterGeometry, defaultMeasurementPair, measurementChange } from "./measurement-history.mjs";
import { debriefView } from "./debrief-view.mjs";
import { timelineEntries, timelineFilter, nextRelease, trajectoryAtHorizon } from "./clinical-timeline.mjs";
import { filterInvestigations, investigationGroups } from "./investigation-search.mjs";
import { EvidenceCitationToggle } from "./ClinicalCitationControls";
import { StudyExportControls } from "./StudyExportControls";
import { valueText, referenceText, referenceIntervalGeometry } from "./laboratory-display.mjs";
import { GameIcon, RoomArtwork } from "./GameArtwork";

export function clinicalTime(ms: number) {
  if (ms < 60000) return (ms / 1000).toFixed(1) + " s";
  const minutes = Math.floor(ms / 60000), hours = Math.floor(minutes / 60);
  return hours ? hours + " h" + (minutes % 60 ? " " + minutes % 60 + " min" : "") : minutes + " min";
}

function Vitals({ value, tiles=false }: { value: ClinicalVitals; tiles?:boolean }) {
  const values = [
    ["Temperature", value.temperature_c + " °C"], ["Respiratory rate", value.respiratory_rate + " /min"],
    ["SpO₂", value.spo2_percent + "%"], ["Pulse", value.heart_rate + " /min"],
    ["Blood pressure", value.blood_pressure + " mmHg"],
  ];
  return <dl className={tiles?"work-vital-tiles":"work-review-details"}>{values.map(([label, reading]) =>
    tiles ? <div key={label}><dt>{label}</dt><dd>{reading}</dd></div> :
      <React.Fragment key={label}><dt>{label}</dt><dd>{reading}</dd></React.Fragment>)}</dl>;
}

export function ClinicalOverview({ projection, navigate }: {
  projection: Projection; navigate: (section: "interview" | "examinations" | "investigations" | "reasoning") => void;
}) {
  const c = projection.data.clinical!;
  const focusedJudgment=["focused-judgment/adrenal/1","focused-judgment/thyroid/1","focused-judgment/nutrition/1"].includes(c.presentation.practice_version ?? "");
  const pending=c.orders.filter(o=>["ordered","processing"].includes(o.status)).length;
  return <>
    <section className="work-card work-presenting work-ward-overview">
      <div className="work-ward-layout">
        <div className="work-ward-patient">
          <div className="work-ward-intro">
            <span className="work-hero-kicker">Training ward / Patient room</span>
            <h2>Presenting patient</h2>
            <p className="work-complaint"><strong>{c.presentation.chief_complaint}</strong></p>
            <p>{c.presentation.age} years · {c.presentation.sex} · {c.presentation.setting}</p>
            <a className="work-ward-jump" href="#assessment-stations">Open assessment stations</a>
          </div>
          <div className="work-ward-observations">
            <h3>Current observations</h3><Vitals value={c.current_vitals} tiles />
            <p className="work-ward-activity"><span><strong>{c.evidence.length}</strong> recorded evidence items</span><span><strong>{pending}</strong> pending investigations</span></p>
          </div>
        </div>
        <section className="work-ward-map" id="assessment-stations" tabIndex={-1} aria-label="Assessment stations">
          <div className="work-ward-map-heading"><div><h2>Assess the patient</h2><p>Choose any station to open your clinical tools.</p></div><span className="work-ward-map-tag">2D ward</span></div>
          <div className="work-room-stage">
            <RoomArtwork/>
            <div className="work-station-grid work-room-stations">
              {([
                ["interview","Interview","Patient history","01"],
                ["examinations","Examine","Physical findings","02"],
                ["investigations","Investigate","Tests and reports","03"],
                ["reasoning","Prepare diagnosis","Evidence and differential","04"]
              ] as const).map(([id,label,description,index])=><button key={id} className={"work-station work-room-hotspot work-hotspot-"+id} aria-label={label} onClick={()=>navigate(id)}>
                <span className="work-station-icon"><GameIcon name={id}/></span>
                <span className="work-hotspot-copy"><strong>{label}</strong><small>{description}</small></span>
                <span className="work-station-number" aria-hidden="true">{index}</span>
              </button>)}
            </div>
          </div>
          <p className="work-ward-caption">Illustrated training room; only the case record contains clinical findings.</p>
        </section>
      </div>
      <div className="work-ward-notes">
        <p className="work-muted">Fictional teaching encounter. Findings and results share a versioned case model.</p>
        {c.presentation.practice_version && projection.status === "active" &&
          <p className="work-muted">{focusedJudgment
            ? "Focused judgment practice. The broad assessment family is known; the underlying fictional findings and conclusion are not."
            : ["mixed-practice/7","mixed-practice/8","mixed-practice/9","mixed-practice/10"].includes(c.presentation.practice_version ?? "")
            ? "Mixed-case practice. The family is withheld until feedback; the assessment menu is shared. Some requests may not be modeled."
            : "Mixed-case practice. The family is withheld until feedback; available tests remain model-specific."}</p>}
        {c.presentation.practice_version==="mixed-practice/10"&&projection.status==="active"&&
          <p className="work-muted">In this targeted fictional practice, some authored reference causes cannot be established from the available observations alone. The rubric separates reference matching, cited support and justified uncertainty.</p>}
        {(focusedJudgment || ["mixed-practice/2","mixed-practice/3","mixed-practice/4","mixed-practice/5","mixed-practice/6","mixed-practice/7","mixed-practice/8","mixed-practice/9","mixed-practice/10"].includes(c.presentation.practice_version ?? "")) &&
          <p className="work-muted">Laboratory variation is fictional and bounded; repeat results may differ.</p>}
      </div>
    </section>
    <ClinicalTimeline projection={projection} />
  </>;
}

function ReferenceIntervalPlots({item}:{item:ClinicalEvidence}){
  if(item.kind!=="investigation"||item.body.collection_context?.kind==="historical_chart")return null;
  const rows=(item.body.measurements??[]).flatMap(measurement=>{
    const geometry=referenceIntervalGeometry(measurement);
    return geometry?[{measurement,geometry}]:[];
  });
  if(!rows.length)return null;
  return <details className="work-reference-plots">
    <summary>Visualize recorded reference intervals ({rows.length})</summary>
    <section className="work-reference-graph" aria-label="Plotted reference intervals">
      <p className="work-muted">Recorded fictional values and their provided teaching intervals. Each measurement uses a fixed interval-relative scale; repeated results with the same interval use the same band. An outward arrow means the value is beyond the displayed scale, not a severity or normal or abnormal classification. Context-dependent, one-sided and historical entries are not plotted; the table remains authoritative.</p>
      <div className="work-reference-key"><span><i className="work-band-key" aria-hidden="true"/>Provided interval</span><span><i className="work-marker-key" aria-hidden="true"/>Recorded value</span></div>
      <div className="work-reference-grid">{rows.map(({measurement:m,geometry:g},index)=><article className="work-reference-tile" key={m.name+index}>
        <h4>{m.name}</h4>
        <div className="work-reference-reading">{valueText(m.value,m.unit)}</div>
        <svg viewBox="0 0 100 19" className="work-reference-track" aria-hidden="true" focusable="false">
          <rect x="6" y="7" width="88" height="5" rx="2.5" fill="#d5e0e5"/>
          <rect x={g.lowX} y="7" width={g.highX-g.lowX} height="5" fill="#8bc1b7"/>
          <path d={"M"+g.lowX+" 5v9M"+g.highX+" 5v9"} stroke="#356b67" strokeWidth=".7"/>
          {g.offscale?<path d={g.offscale==="below"?"M2 9.5l5-4v3h4v2H7v3Z":"M98 9.5l-5-4v3h-4v2h4v3Z"} fill="#efb95e" stroke="#30495d" strokeWidth=".8" strokeLinejoin="round"/>:
            <><path d={"M"+g.valueX+" 2v15"} stroke="#233f55" strokeWidth=".8"/>
              <circle cx={g.valueX} cy="9.5" r="2.5" fill="#efb95e" stroke="#30495d" strokeWidth=".8"/></>}
        </svg>
        <div className="work-reference-label">Interval: {referenceText(m.reference,m.unit)}</div>
        {g.offscale&&<div className="work-reference-offscale">{g.offscale==="below"?"Below":"Above"} displayed scale</div>}
      </article>)}</div>
    </section>
  </details>;
}

export function ClinicalEvidenceCard({ item, client, allowCitation=false, visualizeReference=false }: { item: ClinicalEvidence; client?: WorkspaceClient; allowCitation?:boolean; visualizeReference?:boolean }) {
  return <article className="work-clinical-evidence">
    <h3>{item.label}</h3>
    <p className="work-muted">{item.id} · recorded {clinicalTime(item.at_ms)}
      {item.source_ms !== item.at_ms && " · " + (item.body.collection_context?.kind === "historical_chart"
        ? "chart checked " : "collected ") + clinicalTime(item.source_ms)}</p>
    {item.acquisition && <p className="work-muted">Sample {item.acquisition.acquisition_id} · {item.acquisition.method}</p>}
    {item.body.question && <p><strong>{item.body.question}</strong></p>}
    {item.body.answer && <p>{item.body.answer}</p>}
    {item.body.vitals && <Vitals value={item.body.vitals} />}
    {item.body.findings && <ul>{item.body.findings.map(f => <li key={f}>{f}</li>)}</ul>}
    {item.body.measurements && <div className="work-lab-table-scroll" tabIndex={0} role="region" aria-label={"Measurements for "+item.label}><table><thead><tr><th>Measurement</th><th>Result</th><th>{item.body.collection_context?.kind === "historical_chart" ? "Record" : "Reference"}</th></tr></thead>
      <tbody>{item.body.measurements.map(m => <tr key={m.name}><th scope="row">{m.name}</th>
        <td>{valueText(m.value,m.unit)}</td><td>{referenceText(m.reference,m.unit,item.body.collection_context?.kind === "historical_chart")}</td></tr>)}</tbody></table></div>}
    {visualizeReference&&<ReferenceIntervalPlots item={item}/>}
    {item.body.qualitative && <div className="work-lab-table-scroll" tabIndex={0} role="region" aria-label={"Qualitative results for "+item.label}><table><thead><tr><th>Test</th><th>Result</th><th>Reference</th></tr></thead>
      <tbody>{item.body.qualitative.map(m => <tr key={m.name}><th scope="row">{m.name}</th>
        <td>{m.value}</td><td>{m.reference}</td></tr>)}</tbody></table></div>}
    {item.body.artifact && client && <button className="work-secondary" disabled={!client.canAct()}
      onClick={() => void client.inspectWaveform(item.body.artifact!.artifact_id)}>Inspect ECG waveform</button>}
    {item.body.notes?.map(note => <p className="work-muted" key={note}>{note}</p>)}
    {allowCitation&&<EvidenceCitationToggle id={item.id} label={item.label}/> }
  </article>;
}

function reviewCutoff(projection:Projection) {
  if(projection.status!=="encounter_complete")return projection.elapsed_ms;
  const submission=projection.data.submission as {evidence_cutoff_ms?:unknown;submitted_at_ms?:unknown}|undefined;
  const cutoff=submission?.evidence_cutoff_ms;
  return typeof cutoff==="number"&&Number.isSafeInteger(cutoff)&&cutoff>=0&&cutoff===submission?.submitted_at_ms&&cutoff<=projection.elapsed_ms?cutoff:-1;
}
const timelineNames={order:"Investigation ordered",collection:"Sample collected",chart_review:"Historical chart checked",capture:"Investigation captured",cancellation:"Investigation cancelled",release:"Report released",interview:"Patient interview",examination:"Examination recorded"};
function ClinicalTimeline({projection}:{projection:Projection}) {
  const c=projection.data.clinical!;
  const [category,setCategory]=React.useState("all"),[limit,setLimit]=React.useState(10);
  React.useEffect(()=>{setCategory("all");setLimit(10);},[projection.target_id]);
  const cutoff=reviewCutoff(projection);
  const rows=timelineEntries(c,cutoff),filtered=timelineFilter(rows,category);
  const evidence=new Map(c.evidence.map(e=>[e.id,e]));
  return <section className="work-card"><h2>Encounter timeline</h2>
    <p className="work-muted">Recorded activity, most recent first. Equal timestamps do not imply a finer event order. Actual capture events may be shown before release, but withheld results cannot be reviewed or cited. Expected times are not completed events.</p>
    <div className="work-form"><label>Timeline category<select value={category} onChange={event=>{setCategory(event.target.value);setLimit(10);}}>
      <option value="all">All activity</option><option value="interview">Patient interview</option>
      <option value="examination">Examinations</option><option value="investigation">Investigations</option>
    </select></label></div>
    <p className="work-muted" role="status">Showing {Math.min(limit,filtered.length)} of {filtered.length} recorded events.</p>
    {filtered.length?<ol className="work-timeline" aria-label="Recorded encounter events">{filtered.slice(0,limit).map(row=>{
      const item=row.evidenceId?evidence.get(row.evidenceId):undefined;
      return <li key={row.id} data-event-kind={row.kind}><div className="work-timeline-time">
        <span className="work-timeline-icon"><GameIcon name={row.kind==="interview"?"interview":row.kind==="examination"?"examinations":row.kind==="chart_review"?"overview":row.kind==="release"?"reasoning":"investigations"}/></span>
        <span>{clinicalTime(row.atMs)}</span></div><div className="work-timeline-body">
        <small className="work-timeline-kind">{row.historical&&row.kind==="release"?"Historical report released":timelineNames[row.kind]}</small>
        <strong>{row.label}</strong>{row.preview&&<p>{row.preview}</p>}
        {!!row.status&&<p className="work-muted">Current status: {row.status.replaceAll("_"," ")}{row.expectedAtMs!==undefined?` · Expected ${clinicalTime(row.expectedAtMs)}`:""}</p>}
        {row.historicalDaysBefore!==undefined&&<p className="work-muted">Prior sample: {row.historicalDaysBefore} days before encounter.</p>}
        {item&&<details><summary>Review recorded observation</summary><ClinicalEvidenceCard item={item} allowCitation={projection.status==="active"}/></details>}
      </div></li>;
    })}</ol>:<div className="work-timeline-empty"><span className="work-timeline-icon"><GameIcon name="overview"/></span><p>No recorded events in this view.</p></div>}
    {filtered.length>limit&&<button className="work-secondary" onClick={()=>setLimit(n=>n+10)}>Show earlier events</button>}
  </section>;
}

export function ClinicalExaminations({ projection, client }: { projection: Projection; client: WorkspaceClient }) {
  const c = projection.data.clinical!, disabled = !client.canAct() || projection.status !== "active";
  const exams = c.evidence.filter(e => e.kind === "examination");
  return <>
    <section className="work-card"><h2>Physical examination</h2>
      <p>Choose an examination to record the findings at the current clinical time.</p>
      {["mixed-practice/7","mixed-practice/8","mixed-practice/9","mixed-practice/10"].includes(c.presentation.practice_version ?? "") && projection.status === "active" && <p className="work-muted">The same menu is offered across this practice format. An unmodeled examination records no findings.</p>}
      <ul className="work-list">{c.exams.map(exam => <li key={exam.id}><strong>{exam.label}</strong>
        <button disabled={disabled} onClick={() => void client.command("clinical_examine", { exam_id: exam.id })}>Examine</button>
      </li>)}</ul>
    </section>
    <section className="work-card"><h2>Recorded examinations</h2>
      {exams.length ? exams.map(e => <ClinicalEvidenceCard key={e.id} item={e} allowCitation/>) : <p>No examinations recorded.</p>}
    </section>
  </>;
}

function ClinicalMeasurementHistory({ projection }: { projection: Projection }) {
  const cutoff=reviewCutoff(projection);
  const groups = measurementHistory(projection.data.clinical?.evidence, cutoff);
  const [selected, setSelected] = React.useState("");
  const [sampleChoice,setSampleChoice]=React.useState({scope:"",baselineId:"",followupId:""});
  if (!groups.length) return null;
  const g = groups.find(x => x.key === selected) || groups[0];
  const scope=JSON.stringify([projection.target_id,g.key]);
  const available=(id:string)=>id===""||g.current.some(p=>p.evidenceId===id);
  const pair=sampleChoice.scope===scope&&available(sampleChoice.baselineId)&&available(sampleChoice.followupId)
    ? sampleChoice:defaultMeasurementPair(g);
  const change=measurementChange(g,pair.baselineId,pair.followupId);
  const changeReasons={
    select_two_samples:"Choose two distinct current released samples.",
    same_sample:"Select two different samples.",
    same_acquisition:"These records refer to the same acquisition.",
    identity_or_method_unknown:"The acquisition identity or reported method is unavailable.",
    different_method_or_panel:"Choose two samples from the same reported panel and method.",
    followup_not_later:"The follow-up must be collected after the baseline."
  };
  const sampleLabel=(p:typeof g.current[number])=>`${clinicalTime(p.sourceMs)} · ${p.value} ${g.unit} · ${p.label} · ${p.evidenceId}`;
  const formatDelta=(value:number,precision=6)=>`${value>0?"+":""}${Number(value.toPrecision(precision))}`;
  const plot = scatterGeometry(g.current);
  const axis = (value: number) => Number(value.toPrecision(4)).toString();
  return <section className="work-card"><h2>Compare released measurements</h2>
    <p className="work-muted">Only released numeric results in this encounter are compared. Points show individual collected samples, not interpolated values or diagnostic conclusions.</p>
    <div className="work-form"><label>Measurement to compare
      <select value={g.key} onChange={event => setSelected(event.target.value)}>
        {groups.map(x => <option key={x.key} value={x.key}>{x.name} ({x.unit})</option>)}
      </select>
    </label></div>
    {g.mixedMethods && <p className="work-muted">These samples have different reported methods. Interpret differences in context.</p>}
    {g.distinctTimes < g.current.length && <p className="work-muted">Some readings share a collection time; points may overlap. The table retains each source.</p>}
    {plot ? <figure className="work-lab-plot">
      <svg viewBox={`0 0 ${plot.width} ${plot.height}`} role="img"
           aria-label={`Released ${g.name} samples in ${g.unit} by collection time`}>
        <title>{g.name} collected sample values ({g.unit})</title>
        <line x1={plot.left} y1={plot.top} x2={plot.left} y2={plot.height-plot.bottom} className="work-lab-axis" />
        <line x1={plot.left} y1={plot.height-plot.bottom} x2={plot.width-plot.right} y2={plot.height-plot.bottom} className="work-lab-axis" />
        <text x={plot.left-7} y={plot.top+4} textAnchor="end">{axis(plot.maximum)}</text>
        <text x={plot.left-7} y={plot.height-plot.bottom+4} textAnchor="end">{axis(plot.minimum)}</text>
        <text x={plot.left} y={plot.height-20} textAnchor="start">{clinicalTime(plot.startMs)}</text>
        <text x={plot.width-plot.right} y={plot.height-20} textAnchor="end">{clinicalTime(plot.endMs)}</text>
        {plot.points.map(p => <circle key={p.evidenceId} cx={p.x} cy={p.y} r="4.5" className="work-lab-point">
          <title>{clinicalTime(p.sourceMs)}: {p.value} {g.unit}</title>
        </circle>)}
      </svg>
      <figcaption className="work-muted">Current encounter collection times only. Prior chart results, if available, are shown separately below.</figcaption>
    </figure> : <p className="work-muted">A time plot needs at least two distinct current collection times.</p>}
    {g.current.length>=2&&<section className="work-lab-compare" aria-label="Observed sample change">
      <h3>Observed sample change</h3>
      <p className="work-muted">Select exact released acquisitions. Historical records and different methods are not used in this calculation.</p>
      <div className="work-lab-pair work-form">
        <label>Baseline sample<select value={pair.baselineId}
          onChange={event=>setSampleChoice({scope,baselineId:event.target.value,followupId:pair.followupId})}>
          <option value="">Choose sample</option>
          {g.current.map(p=><option key={p.evidenceId} value={p.evidenceId}>{sampleLabel(p)}</option>)}
        </select></label>
        <label>Follow-up sample<select value={pair.followupId}
          onChange={event=>setSampleChoice({scope,baselineId:pair.baselineId,followupId:event.target.value})}>
          <option value="">Choose sample</option>
          {g.current.map(p=><option key={p.evidenceId} value={p.evidenceId}>{sampleLabel(p)}</option>)}
        </select></label>
      </div>
      {change.status==="comparable"?<>
        <p><strong>Observed change:</strong> <output aria-label="Observed absolute change">{formatDelta(change.absoluteDelta)} {change.unit}</output>
          {change.percentDelta!==null&&<span className="work-muted"> ({formatDelta(change.percentDelta,3)}%)</span>}</p>
        <p className="work-muted">Collection gap: {clinicalTime(change.elapsedMs)} · {change.baseline.method}. Descriptive difference, not clinical significance.</p>
        {trajectoryAtHorizon(change.followup.sourceMs)&&<p className="work-muted">Follow-up is at or beyond the six-hour authored model boundary. Later measured differences can reflect fictional variation without further modeled progression.</p>}
      </>:<p className="work-muted" role="status">{changeReasons[change.reason]}</p>}
    </section>}
    <div className="work-table-scroll"><table aria-label={`${g.name} released samples`}>
      <thead><tr><th>Collection time</th><th>Result</th><th>Method / source</th><th>Evidence</th></tr></thead>
      <tbody>
        {g.historical.map(h => <tr key={h.evidenceIds.join(",")}>
          <th scope="row">Prior chart: {h.daysBefore} days before encounter</th>
          <td>{h.value} {g.unit}</td><td>Historical record</td><td>{h.evidenceIds.join(", ")}</td>
        </tr>)}
        {g.current.map(p => <tr key={p.evidenceId}>
          <th scope="row">{clinicalTime(p.sourceMs)}</th>
          <td>{p.value} {g.unit}<small className="work-muted work-lab-reference">{p.reference}</small></td>
          <td>{p.label}<small className="work-muted work-lab-reference">{p.method}</small></td>
          <td>{p.evidenceId}</td>
        </tr>)}
      </tbody>
    </table></div>
  </section>;
}

export function ClinicalInvestigations({ projection, client }: { projection: Projection; client: WorkspaceClient }) {
  const c = projection.data.clinical!, disabled = !client.canAct() || projection.status !== "active";
  const [query,setQuery]=React.useState(""),[category,setCategory]=React.useState("all");
  React.useEffect(()=>{setQuery("");setCategory("all");},[projection.target_id]);
  const groups=investigationGroups(c.investigations),activeCategory=groups.some(g=>g.id===category)?category:"all";
  const filtered=filterInvestigations(c.investigations,query,activeCategory);
  const next=nextRelease(c.orders,projection.elapsed_ms);
  const awaiting=c.orders.filter(o=>["ordered","processing"].includes(o.status)).length;
  const released=c.orders.filter(o=>o.status==="released" && c.evidence.some(e=>e.id===o.evidence_id&&e.kind==="investigation")).length;
  const other=c.orders.length-awaiting-released;
  function jump(id:string){const heading=document.getElementById(id);heading?.scrollIntoView({block:"start"});heading?.focus({preventScroll:true});}
  return <>
    <section className="work-card"><h2>Order investigations</h2>
      <p>Results are collected and released on the clinical clock. Advance time to receive them.</p>
      <section className="work-dispatch" aria-label="Investigation dispatch board">
        <div className="work-dispatch-heading"><RoomArtwork variant="lab"/>
          <div><h3>Lab &amp; diagnostics</h3><span>Encounter orders, not predicted findings</span></div></div>
        <div className="work-dispatch-totals">
          <div className="work-dispatch-number"><strong>{awaiting}</strong> awaiting report</div>
          <div className="work-dispatch-number"><strong>{released}</strong> released</div>
          <div className="work-dispatch-number"><strong>{other}</strong> other outcomes</div>
        </div>
        {!!c.orders.length&&<svg className="work-dispatch-meter" viewBox="0 0 100 6" preserveAspectRatio="none" aria-hidden="true">
          <rect x="0" y="0" width={100*awaiting/c.orders.length} height="6" fill="#ecd5a0"/>
          <rect x={100*awaiting/c.orders.length} y="0" width={100*released/c.orders.length} height="6" fill="#8dd3c0"/>
          <rect x={100*(awaiting+released)/c.orders.length} y="0" width={100*other/c.orders.length} height="6" fill="#b5c3d6"/>
        </svg>}
        <p>{next?"Next expected report: "+clinicalTime(next.atMs):"No further report currently scheduled."}</p>
      </section>
      {["mixed-practice/7","mixed-practice/8","mixed-practice/9","mixed-practice/10"].includes(c.presentation.practice_version ?? "") && projection.status === "active" && <p className="work-muted">The same menu is offered across this practice format. Unmodeled requests return no observation and must not be interpreted as normal results.</p>}
      <div className="work-investigation-filter work-form">
        <label>Search investigations<input type="search" value={query} onChange={event=>setQuery(event.target.value)} placeholder="e.g. CBC, cortisol, ECG"/></label>
        <label>Investigation category<select value={activeCategory} onChange={event=>setCategory(event.target.value)}>
          {groups.map(g=><option key={g.id} value={g.id}>{g.label} ({g.count})</option>)}
        </select></label>
        {(query||activeCategory!=="all")&&<button className="work-secondary" onClick={()=>{setQuery("");setCategory("all");}}>Clear investigation filter</button>}
      </div>
      <p className="work-muted" role="status">Showing {filtered.length} of {c.investigations.length} investigation choices.</p>
      <div className="work-actions"><button className="work-secondary" onClick={()=>jump("clinical-orders")}>View orders</button>
        <button className="work-secondary" onClick={()=>jump("clinical-released")}>View released reports</button></div>
      {!filtered.length&&<p>No matching investigation choices.</p>}
      <div className="work-actions work-time-actions" role="group" aria-label="Advance clinical time">
        {[["5 min", 300000], ["15 min", 900000], ["1 h", 3600000]].map(([label, duration]) =>
          <button key={label} className="work-secondary" disabled={disabled}
            onClick={() => void client.command("wait", { duration_ms: duration })}>Advance {label}</button>)}
        {next&&<button className="work-next-report" disabled={disabled} onClick={()=>{
          const latest=client.getSnapshot().projection;
          if(latest?.target_id!==projection.target_id||latest.revision!==projection.revision)return;
          void client.command("wait",{duration_ms:next.durationMs});
        }}>Advance to next expected report ({clinicalTime(next.durationMs)})</button>}
      </div>
      {next&&<p className="work-muted">{next.count} pending report{next.count===1?"":"s"} expected at {clinicalTime(next.atMs)}. Other scheduled activity may occur; no report is guaranteed until released.</p>}
      <ul className="work-list work-investigation-catalog">{filtered.map(test => {
        const pending = c.orders.some(o => o.test_id === test.id && ["ordered", "processing"].includes(o.status));
        return <li key={test.id}><div className="work-investigation-name"><strong>{test.label}</strong>
          {pending&&<small className="work-order-chip">Order in progress</small>}</div>
          <button disabled={disabled || pending} onClick={() =>
            void client.command("order_clinical_investigation", { test_id: test.id })}>Order</button></li>;
      })}</ul>
    </section>
    <section className="work-card"><h2 id="clinical-orders" tabIndex={-1}>Investigation orders</h2>
      {c.orders.length ? <ul className="work-list">{c.orders.map(order => {
        const report=c.evidence.find(e=>e.id===order.evidence_id&&e.kind==="investigation");
        const statusText=order.status==="released"&&report?`Released at ${clinicalTime(report.at_ms)}`:order.status==="cancelled"&&order.cancelled_at_ms!==undefined?`Cancelled at ${clinicalTime(order.cancelled_at_ms)}`:["ordered","processing"].includes(order.status)?`${order.status} · expected ${clinicalTime(order.release_at_ms)}`:order.status.replaceAll("_"," ");
        return <li key={order.order_id}><div><strong>{c.investigations.find(t => t.id === order.test_id)?.label || order.test_id}</strong>
          <small>{statusText}</small></div>{order.cancel_available&&<button className="work-secondary" disabled={disabled}
            onClick={()=>void client.command("cancel_clinical_investigation",{order_id:order.order_id})}>Cancel before collection</button>}</li>;})}</ul> : <p>No orders.</p>}
    </section>
    <ClinicalMeasurementHistory projection={projection} />
    <section className="work-card"><h2 id="clinical-released" tabIndex={-1}>Released reports</h2>
      {c.evidence.some(e => e.kind === "investigation")
        ? c.evidence.filter(e => e.kind === "investigation").map(e => <ClinicalEvidenceCard key={e.id} item={e} client={client} allowCitation visualizeReference/>)
        : <p>No reports have been released.</p>}
    </section>
    {!!c.unavailable_modalities?.length && <section className="work-card">
      <details><summary>Unavailable modalities</summary>
        <ul>{c.unavailable_modalities.map(item => <li key={item.label}>
          <strong>{item.label}</strong> · {item.reason}</li>)}</ul>
      </details>
    </section>}
  </>;
}

export function ClinicalFeedback({ projection, client }: { projection: Projection; client: WorkspaceClient }) {
  const c = projection.data.clinical!, d = projection.data.debrief;
  if (!d) return <p>Feedback is unavailable.</p>;
  const view = debriefView(projection);
  const label = (id: string) => c.diagnosis_catalog.find(item => item.id === id)?.label || id;
  const human = (s: string) => s.replaceAll("_", " ");
  const evidenceGroup = (cited: boolean) => view?.rows.filter(row => row.cited === cited) || [];
  return <>
    <section className="work-card"><div className="work-debrief-hero"><span className="work-hero-kicker">Training ward / Encounter closed</span>
      <h2>Case feedback</h2><p>Review your submitted conclusion and the evidence available at the time.</p></div>
      {!!view?.summary.length&&<section aria-label="Assessment outcome" className="work-outcome">
        <h3>Feedback dimensions</h3><p className="work-muted">Separate outcomes from the fictional rubric, not a single grade or clinical competence score.</p>
        <dl className="work-outcome-grid">{view.summary.map(item=><div key={item.key}
          className={"work-outcome-tile work-outcome-"+(["correct","supported","core_released","covers_reference"].includes(item.status)?"supported":item.status==="appropriate_uncertainty"?"uncertain":["partial","incomplete","insufficient","none_cited","incorrect"].includes(item.status)?"review":"neutral")}>
          <div className="work-outcome-icon"><GameIcon name={item.key==="diagnostic_accuracy"?"reasoning":item.key==="evidence_binding"?"overview":item.key==="test_selection"?"investigations":"library"}/></div>
          <dt>{item.label}</dt><dd>{item.display}</dd>
        </div>)}</dl>
      </section>}
      {view?.submitted && <><h3>Your submission</h3>
        <dl className="work-review-details"><dt>Leading diagnosis</dt><dd>{view.submitted.leading}</dd>
          {!!view.submitted.concurrent.length && <><dt>Concurrent diagnoses</dt><dd>{view.submitted.concurrent.join(", ")}</dd></>}
          {!!view.submitted.differential.length && <><dt>Ranked differential</dt><dd>{view.submitted.differential.join(", ")}</dd></>}
          {view.submitted.reasoning && <><dt>Written reasoning</dt><dd>{view.submitted.reasoning}</dd></>}</dl>
      </>}
      <h3>Reference diagnoses</h3><p>{d.reference_diagnoses.map(label).join(" and ")}</p>
      {d.reference_explanation.map(text => <p key={text}>{text}</p>)}
      {view?.deferral && <section className="work-debrief-observation" aria-label="Evidence-bound deferral feedback">
        <h3>Was deferring a specific conclusion justified?</h3>
        <p className="work-muted">The reference diagnoses above describe the authored fictional model, not necessarily a conclusion established by the available observations.</p>
        <p>{view.deferral.explanation}</p>
        <dl className="work-review-details">
          <dt>Modeled conclusions supported by all released evidence</dt><dd>{view.deferral.supported.join(", ")||"None"}</dd>
          <dt>Core investigations not cited</dt><dd>{view.deferral.missingCore.join(", ")||"None"}</dd>
          <dt>Examinations not cited</dt><dd>{view.deferral.missingExams.join(", ")||"None"}</dd>
          <dt>Grounded history topics cited (fictional rubric minimum 2)</dt><dd>{view.deferral.historyTopics??"Unavailable"}</dd>
        </dl>
      </section>}

      {Object.entries(d.dimensions).filter(([key])=>!(key==="diagnostic_accuracy"&&view?.deferral)).map(([key, value]) => <details key={key}>
        <summary>{human(key)} details</summary>
        {key === "evidence_binding" && view && (view.citedFindings.length > 0 || view.missingFindings.length > 0) ? <>
          {!!view.citedFindings.length && <><h4>Requirements met by citations</h4><ul>{view.citedFindings.map(s => <li key={s}>{s}</li>)}</ul></>}
          {!!view.missingFindings.length && <><h4>Requirements still missing</h4><ul>{view.missingFindings.map(s => <li key={s}>{s}</li>)}</ul></>}
          {view.interpretation && <p className="work-muted">{view.interpretation}</p>}
        </> : key === "test_selection" && view?.missingTests.length ? <>
          <h4>Core investigations unreleased at submission</h4><ul>{view.missingTests.map(test => <li key={test.id}>{test.label}</li>)}</ul>
        </> : <dl className="work-review-details">{Object.entries(value).filter(([k]) => k !== "status").map(([k, v]) =>
          <React.Fragment key={k}><dt>{human(k)}</dt><dd>{Array.isArray(v)
            ? v.map(x => typeof x === "string" ? label(x) : String(x)).join(", ") || "None" : String(v)}</dd></React.Fragment>)}</dl>}
      </details>)}
      {!!view?.next.length && <><h3>For your next case</h3><ul>{view.next.map(s => <li key={s}>{s}</li>)}</ul></>}
      <h3>Review the recorded evidence</h3>
      <p className="work-muted">Open an observation to review the values and collection context available at submission.</p>
      {view?.rows.length ? [true, false].map(cited => <details className="work-debrief-group" key={String(cited)}>
        <summary>{cited ? "Cited observations" : "Uncited observations"} ({evidenceGroup(cited).length})</summary>
        {evidenceGroup(cited).map(row => <details className="work-debrief-observation" key={row.id}>
          <summary>{row.label} · {row.id.slice(-8)}</summary>
          {row.evidence ? <ClinicalEvidenceCard item={row.evidence} client={client} /> : <p>Observation details are unavailable in this saved encounter.</p>}
        </details>)}
      </details>) : <p>No evidence was recorded.</p>}
      <h3>Limitations</h3>{Object.values(d.uncertainty).map(text => <p key={text}>{text}</p>)}
      <h3>Reference sources</h3><ul>{d.sources.filter(s => s.url.startsWith("https://")).map(s =>
        <li key={s.url}><a href={s.url} target="_blank" rel="noreferrer">{s.title}</a></li>)}</ul>
      <StudyExportControls key={projection.target_id} projection={projection}/>
    </section>
    <section className="work-card"><details><summary>Review the completed encounter timeline and samples</summary>
      <p className="work-muted">Read-only review of recorded observations at the saved submission cutoff. Sample changes are descriptive only.</p>
      <ClinicalTimeline projection={projection}/>
      <ClinicalMeasurementHistory projection={projection}/>
    </details></section>
    {projection.data.review && typeof projection.data.review === "object" &&
      (projection.data.review as { status?: string }).status === "prompted" &&
      <section className="work-card"><h2>Review the case</h2>
        <form className="work-form" onSubmit={event => {
          event.preventDefault(); const form = new FormData(event.currentTarget);
          void client.command("review_case", { rating: Number(form.get("rating")), comment: String(form.get("comment") || "") });
        }}><fieldset disabled={!client.canAct()}>
          <label>Case rating<select name="rating" defaultValue="4">{[1,2,3,4,5].map(n => <option key={n}>{n}</option>)}</select></label>
          <label>Comment<textarea name="comment" maxLength={1200} /></label>
          <div className="work-actions"><button type="submit">Save review</button>
            <button type="button" className="work-secondary" onClick={() => void client.command("skip_review", {})}>Skip review</button></div>
        </fieldset></form>
      </section>}
  </>;
}
