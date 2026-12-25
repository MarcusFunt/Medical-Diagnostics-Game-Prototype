import { useState } from "react";
import { PracticeHero, GameIcon } from "./GameArtwork";
import type { Snapshot } from "./client.mjs";
import { formatTime } from "./view-model.mjs";
import { groupGenerationRoutes,indexCaseLibrary,libraryWindow,LIBRARY_BATCH } from "./case-library.mjs";

type Props={state:Snapshot;enabled:boolean;select:(id:string)=>void;resume:()=>void;start:(id:string,provider?:string,condition?:string)=>void};
type Route=Snapshot["generationRoutes"][number];
const statusLabel=(status:string)=>status==="encounter_complete"?"Completed":status==="restore_blocked"?"Restore blocked":status==="active"?"Active":status;

function RouteCard({route,start,enabled,recommended=false}:{route:Route;start:Props["start"];enabled:boolean;recommended?:boolean}){
  return <article className={recommended?"work-case-card work-case-featured":"work-case-card"}>
    {recommended&&<span className="work-case-tag">Recommended · broad practice</span>}
    <div className="work-case-emblem" aria-hidden="true"><GameIcon name={recommended?"library":"reasoning"}/></div><h3>{route.label.replace(/^(Start |Generate )/,"").replace(/^./, c=>c.toUpperCase())}</h3>
    <p>{route.description}</p>
    <button disabled={!enabled} onClick={()=>start(route.id)}>{route.label}</button>
  </article>;
}

export function CaseLibrary({state,enabled,select,resume,start}:Props){
  const [query,setQuery]=useState("");
  const [status,setStatus]=useState("all");
  const [condition,setCondition]=useState("");
  const q=query.trim().toLocaleLowerCase();
  const [savedLimit,setSavedLimit]=useState(LIBRARY_BATCH),[publishedLimit,setPublishedLimit]=useState(LIBRARY_BATCH);
  const changeQuery=(value:string)=>{setQuery(value);setSavedLimit(LIBRARY_BATCH);setPublishedLimit(LIBRARY_BATCH);};
  const changeStatus=(value:string)=>{setStatus(value);setSavedLimit(LIBRARY_BATCH);};
  const {mixed:practices,judgment,focused,recommended}=groupGenerationRoutes(state.generationRoutes,query);
  const primary=practices.filter(route=>route.id===recommended||route.id==="new-practice-overlap");
  const recommendedRoute=practices.find(route=>route.id===recommended);
  const previous=practices.filter(route=>!primary.includes(route));
  const routes=[...practices,...judgment,...focused];
  const {published,sessions}=indexCaseLibrary(state,query,status);
  const saved=libraryWindow(sessions,savedLimit),available=libraryWindow(published,publishedLimit);
  const fixture=state.catalog.includes("Fixture-A");
  const current=state.phase==="ready" && !state.issue && state.projection?.status==="active" &&
    state.projection.data.continuation_status!=="restore_blocked" ? state.projection.data.clinical : undefined;
  return <>
    {!current && <PracticeHero recommendedLabel={recommendedRoute?.label} onStart={recommendedRoute?()=>start(recommendedRoute.id):undefined} enabled={enabled}/>}
    {current && <section className="work-resume" aria-label="Continue current case">
      <div><span className="work-context-caption">In progress · fictional assessment</span>
        <h2>{current.presentation.chief_complaint}</h2>
        <p>{current.presentation.age} years · {current.presentation.sex} · {formatTime(state.projection!.elapsed_ms)}</p>
      </div><button disabled={!enabled} onClick={resume}>Resume current encounter</button>
    </section>}
    <section className="work-card work-case-search" id="library-search" tabIndex={-1}>
      <div><h2>Find a fictional assessment</h2><p className="work-muted">Choose an unseen mixed case, focus on a system, or continue an existing encounter.</p></div>
      <label>Filter clinical cases<input type="search" value={query} onChange={event=>changeQuery(event.target.value)} placeholder="e.g. renal, anaemia, respiratory"/></label>
      {query&&<button className="work-secondary" onClick={()=>changeQuery("")}>Clear filter</button>}
    </section>
    <nav className="work-case-jump" aria-label="Case library categories">
      {!!practices.length&&<a href="#library-practice">Mixed practice</a>}
      {!!judgment.length&&<a href="#library-judgment">Focused judgment</a>}
      {!!focused.length&&<a href="#library-focused">Focused assessments</a>}
      <a href="#library-saved">Saved encounters ({state.sessions.length})</a>
      <a href="#library-published">Published cases</a>
      <a href="#library-fixtures">Engineering fixtures</a>
    </nav>
    {state.generationRoutes.length===0&&<section className="work-card"><h2>Case generation unavailable</h2><p>Existing encounters remain accessible.</p></section>}
    {!!practices.length&&<section className="work-card" id="library-practice">
      <h2>Mixed practice</h2><p className="work-muted">The underlying family is not announced until case feedback. Earlier formats remain available for saved-game continuity.</p>
      {!!primary.length&&<div className="work-case-grid work-current-practices">{primary.map(route=><RouteCard key={route.id} route={route} start={start} enabled={enabled}
        recommended={route.id===recommended}/>)}</div>}
      {!!previous.length&&<><h3 className="work-archive-heading">Earlier practice formats</h3>
        <p className="work-muted">Available for comparison and continuity with older encounters.</p>
        <div className="work-case-grid work-previous-practices">{previous.map(route=><RouteCard key={route.id} route={route} start={start} enabled={enabled}/>)}</div></>}
    </section>}
    {!!judgment.length&&<section className="work-card" id="library-judgment"><h2>Focused judgment practice</h2>
      <p className="work-muted">The broad family is known. Assess uncertain findings with fictional laboratory variation and defer a specific conclusion only when the evidence warrants it.</p>
      <div className="work-case-grid">{judgment.map(route=><RouteCard key={route.id} route={route} start={start} enabled={enabled}/>)}</div>
    </section>}
    {!!focused.length&&<section className="work-card" id="library-focused"><h2>Focused assessments</h2>
      <p className="work-muted">Choose the mechanism you want to explore.</p>
      <div className="work-case-grid">{focused.map(route=><RouteCard key={route.id} route={route} start={start} enabled={enabled}/>)}</div>
    </section>}
    {q&&!routes.length&&!published.length&&!sessions.length&&<section className="work-card"><h2>No matching clinical cases</h2><p>Try a different search or clear the filter.</p></section>}
    <section className="work-card" id="library-saved"><div className="work-card-heading"><h2>Saved encounters</h2>
      <label className="work-case-filter">Status <select aria-label="Filter saved encounters by status" value={status} onChange={event=>changeStatus(event.target.value)}>
        <option value="all">All</option><option value="active">Active</option><option value="encounter_complete">Completed</option><option value="restore_blocked">Restore blocked</option>
      </select></label></div>
      <ul className="work-list work-case-saved">{saved.shown.map(({session,index,clinical})=><li key={session.playthrough_id}>
        <div><strong>{clinical?.label||session.case_id}</strong>{clinical?.complaint&&<small>{clinical.complaint}</small>}<small>{statusLabel(session.status)} · {formatTime(session.elapsed_ms)} · {session.case_id.slice(-6)}</small></div>
        <button disabled={!enabled} className={state.projection?.target_id===session.playthrough_id?"":"work-secondary"}
          aria-current={state.projection?.target_id===session.playthrough_id?"true":undefined}
          aria-label={`Open encounter ${index+1}, ${session.case_id}, ${session.status}, ${formatTime(session.elapsed_ms)}`}
          onClick={()=>select(session.playthrough_id)}>Open encounter</button></li>)}</ul>
      {!!sessions.length&&<p className="work-muted" role="status">Showing {saved.shown.length} of {saved.total} matching saved encounters.</p>}
      {saved.remaining>0&&<button className="work-secondary" onClick={()=>setSavedLimit(n=>n+LIBRARY_BATCH)}>Show more saved encounters ({saved.remaining} remaining)</button>}
      {!sessions.length&&<p>No saved encounters match this filter.</p>}
    </section>
    <section className="work-card" id="library-published"><h2>Published cases</h2><p className="work-muted">Replay a previously generated fictional case in a new encounter.</p>
      <ul className="work-list work-case-saved">{available.shown.map(({id,clinical})=><li key={id}><div><strong>{clinical!.label}</strong><small>{clinical!.complaint}</small></div>
        <button className="work-secondary" disabled={!enabled} onClick={()=>start(id)}>{`Play · ${clinical!.label} · ${id.slice(-6)}`}</button></li>)}</ul>
      {!!published.length&&<p className="work-muted" role="status">Showing {available.shown.length} of {available.total} matching published cases.</p>}
      {available.remaining>0&&<button className="work-secondary" onClick={()=>setPublishedLimit(n=>n+LIBRARY_BATCH)}>Show more published cases ({available.remaining} remaining)</button>}
      {!published.length&&<p>No published clinical cases match this filter.</p>}
    </section>
    <section className="work-card" id="library-fixtures"><h2>Engineering and reference fixtures</h2>
      <p className="work-muted">These validate software, data and physiology providers; they do not represent scored clinical training cases.</p>
      <div className="work-actions">
        {state.catalog.filter(id=>!state.clinicalCases?.some(c=>c.id===id)).map(id=><button key={id} disabled={!enabled} className="work-secondary" onClick={()=>start(id)}>{`New play · ${id}`}</button>)}
        {fixture&&state.platformCatalog.length>0&&<button disabled={!enabled} className="work-secondary" onClick={()=>start("Fixture-A","waveform-1")}>New provider encounter · Fixture-A</button>}
        {fixture&&state.platformCatalog.some(i=>i.configuration_id==="investigations-1")&&<button disabled={!enabled} className="work-secondary" onClick={()=>start("Fixture-A","investigations-1")}>New investigation fixture</button>}
        {fixture&&state.platformCatalog.some(i=>i.configuration_id==="investigations-2")&&<button disabled={!enabled} className="work-secondary" onClick={()=>start("Fixture-A","investigations-2")}>New extended investigation fixture</button>}
        {fixture&&state.platformCatalog.some(i=>i.configuration_id==="waveform-adapters-1")&&<button disabled={!enabled} className="work-secondary" onClick={()=>start("Fixture-A","waveform-adapters-1")}>New waveform adapter encounter</button>}
        {fixture&&state.platformCatalog.some(i=>i.configuration_id==="ptb-xl-1")&&<button disabled={!enabled} className="work-secondary" onClick={()=>start("Fixture-A","ptb-xl-1")}>New PTB-XL reference encounter</button>}
        {fixture&&state.platformCatalog.some(i=>i.configuration_id==="reference-data-1")&&<button disabled={!enabled} className="work-secondary" onClick={()=>start("Fixture-A","reference-data-1")}>New reference dataset encounter</button>}
      </div>
      {!!state.pulseConditions.length&&<div className="work-form work-case-pulse">
        <label>Pulse engineering condition<select value={condition} onChange={e=>setCondition(e.target.value)}>
          <option value="">Select a condition</option>{state.pulseConditions.map(item=><option key={item.id} value={item.id}>{item.label}</option>)}
        </select></label>
        <button disabled={!enabled||!condition} onClick={()=>start("Fixture-A",undefined,condition)}>New Pulse condition encounter</button>
      </div>}
    </section>
  </>;
}
