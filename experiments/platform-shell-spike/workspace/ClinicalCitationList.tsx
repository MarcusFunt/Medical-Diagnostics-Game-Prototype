import { useState } from "react";
import type { ClinicalEvidence } from "./client.mjs";
import { citationRows, MAX_CITATIONS, type CitationFilter } from "./citation-view.mjs";
import { ClinicalEvidenceCard, clinicalTime } from "./clinical-workspace";
import { GameIcon } from "./GameArtwork";
import { PinnedEvidenceTray } from "./PinnedEvidenceTray";

const labelKind={interview:"History",examination:"Examination",investigation:"Investigation"};
export function ClinicalCitationList({items,cited,change}:{items:ClinicalEvidence[];cited:string[];change:(id:string,checked:boolean)=>void}){
  const [query,setQuery]=useState("");
  const [filter,setFilter]=useState<CitationFilter>("all");
  const rows=citationRows(items,cited,filter,query);
  const citedCount=items.filter(item=>cited.includes(item.id)).length;
  return <section className="work-citation-list" aria-label="Clinical evidence citation browser">
    <p className="work-muted" role="status">{citedCount} of {items.length} recorded evidence items cited. Showing {rows.length}.</p>
    <PinnedEvidenceTray items={items} cited={cited} change={change}/>
    <section className="work-evidence-inventory" aria-label="Evidence inventory">
      {(["interview","examination","investigation"] as const).map(kind=>{
        const recorded=items.filter(item=>item.kind===kind);
        const selected=recorded.filter(item=>cited.includes(item.id)).length;
        return <div key={kind} data-evidence-kind={kind}>
          <div className="work-inventory-label"><span className="work-inventory-icon"><GameIcon name={kind==="interview"?"interview":kind==="examination"?"examinations":"investigations"}/></span><strong>{labelKind[kind]}</strong></div>
          <span className="work-inventory-count">{recorded.length} recorded</span><span className="work-inventory-cited">{selected} cited</span>
        </div>;
      })}
    </section>
    <p className="work-muted">Submission limit: {cited.length} / {MAX_CITATIONS} citations selected.</p>
    {cited.length>=MAX_CITATIONS&&<p role="status">Citation limit reached. Remove an existing citation before adding another.</p>}
    {!!items.length&&<div className="work-citation-filters">
      <label>Evidence category<select value={filter} onChange={event=>setFilter(event.target.value as CitationFilter)}>
        <option value="all">All recorded evidence</option><option value="cited">Cited only</option>
        <option value="interview">Patient history</option><option value="examination">Examinations</option>
        <option value="investigation">Investigations</option>
      </select></label>
      <label>Search recorded evidence<input type="search" value={query} onChange={event=>setQuery(event.target.value)} placeholder="e.g. creatinine, cough"/></label>
      {(query||filter!=="all")&&<button type="button" className="work-secondary" onClick={()=>{setFilter("all");setQuery("");}}>Clear evidence filter</button>}
    </div>}
    {!items.length&&<p>No clinical evidence has been recorded.</p>}
    {!!items.length&&!rows.length&&<p>No recorded observations match the filter. Your citations are unchanged.</p>}
    <p className="work-muted">Review observations before citing them. Filters never remove citations; no hidden diagnosis or recommended evidence is displayed.</p>
    {rows.map(({item,index})=><article key={item.id} className={"work-citation-row"+(cited.includes(item.id)?" work-citation-selected":"")}>
      <label className="work-citation-check"><input type="checkbox" checked={cited.includes(item.id)} disabled={!cited.includes(item.id)&&cited.length>=MAX_CITATIONS}
        onChange={event=>change(item.id,event.target.checked)}/><span>Cite {item.label}{index?` (${index+1})`:""} · {item.id.slice(-8)}</span></label>
      <p className="work-citation-meta"><span className={"work-citation-kind work-citation-kind-"+item.kind}><GameIcon name={item.kind==="interview"?"interview":item.kind==="examination"?"examinations":"investigations"}/>{labelKind[item.kind]}</span>{item.body.collection_context?.kind==="historical_chart"?
        `Chart checked ${clinicalTime(item.source_ms)}`:item.kind==="investigation"?`Collected ${clinicalTime(item.source_ms)} · released ${clinicalTime(item.at_ms)}`:
        `Recorded ${clinicalTime(item.at_ms)}`}</p>
      <details className="work-citation-details"><summary>Review {item.label} observation</summary>
        <div className="work-citation-preview"><ClinicalEvidenceCard item={item}/></div>
        {item.body.artifact&&<p className="work-muted">Open Investigations to inspect the released waveform.</p>}
      </details>
    </article>)}
  </section>;
}
