import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import type { ClinicalEvidence } from "./client.mjs";
import { ClinicalEvidenceCard, clinicalTime } from "./clinical-workspace";
import { pinnedCitationRows } from "./citation-view.mjs";
import { GameIcon } from "./GameArtwork";
import { valueText } from "./laboratory-display.mjs";

const kinds={interview:"History",examination:"Examination",investigation:"Investigation"} as const;
const icon=(kind:ClinicalEvidence["kind"])=>kind==="interview"?"interview":kind==="examination"?"examinations":"investigations";

// Previews preserve the record's original order and exact text/values.
// They are explicitly excerpts, never a ranked list of key findings.
function PinnedPreview({item}:{item:ClinicalEvidence}){
  const b=item.body;
  const text=item.kind==="interview"?b.answer:item.kind==="examination"?b.findings?.[0]:undefined;
  if(typeof text==="string"&&text.trim()){
    const chars=Array.from(text),excerpt=chars.slice(0,132).join("");
    return <p className="work-pin-excerpt"><span>Recorded excerpt</span>{excerpt}{chars.length>132?"…":""}</p>;
  }
  const numbers=(b.measurements??[]).slice(0,2);
  if(numbers.length)return <div className="work-pin-excerpt"><span>First {numbers.length} recorded reading{numbers.length===1?"":"s"}</span>
    <dl>{numbers.map((m,i)=><div key={m.name+i}><dt>{m.name}</dt><dd>{valueText(m.value,m.unit)}</dd></div>)}</dl></div>;
  const qualitative=(b.qualitative??[]).slice(0,2);
  if(qualitative.length)return <div className="work-pin-excerpt"><span>First recorded entries</span>
    <dl>{qualitative.map((m,i)=><div key={m.name+i}><dt>{m.name}</dt><dd>{m.value}</dd></div>)}</dl></div>;
  return null;
}
function PinnedSourceDialog({item,close}:{item:ClinicalEvidence;close:()=>void}){
  const dialog=useRef<HTMLDialogElement>(null);
  useEffect(()=>{
    const node=dialog.current;
    if(node&&!node.open)node.showModal();
  },[]);
  return createPortal(<dialog ref={dialog} className="work-pin-dialog" aria-label="Pinned source observation" onClose={close}>
    <header className="work-pin-dialog-header"><div><span className="work-hero-kicker">Clinical desk / Original record</span><h2>Recorded observation</h2></div>
      <button type="button" className="work-secondary" autoFocus onClick={()=>dialog.current?.close()}>Close source</button></header>
    <div className="work-pin-dialog-content">
      <ClinicalEvidenceCard item={item}/>
      {item.body.artifact&&<p className="work-muted">Open Investigations to inspect the released waveform.</p>}
    </div>
  </dialog>,document.body);
}

export function PinnedEvidenceTray({items,cited,change}:{items:ClinicalEvidence[];cited:string[];change:(id:string,checked:boolean)=>void}){
  const pins=pinnedCitationRows(items,cited);
  const [expanded,setExpanded]=useState(false),[sourceId,setSourceId]=useState<string|null>(null);
  const opener=useRef<HTMLButtonElement|null>(null),tray=useRef<HTMLElement>(null);
  const source=pins.find(item=>item.id===sourceId);
  const returnFocus=()=>requestAnimationFrame(()=>{
    if(opener.current?.isConnected)opener.current.focus();
    else tray.current?.focus();
  });
  const close=()=>{setSourceId(null);returnFocus();};
  useEffect(()=>{
    if(sourceId&&!source){setSourceId(null);returnFocus();}
  },[sourceId,source]);
  const shown=expanded?pins:pins.slice(0,6);
  return <section ref={tray} id="pinned-evidence" tabIndex={-1} aria-label="Pinned evidence" className="work-pin-tray">
    <header className="work-pin-heading">
      <span className="work-pin-emblem"><GameIcon name="pin"/></span>
      <div><h3>Pinned evidence</h3><p>Your selected citations, not a recommended workup.</p></div>
      <span className="work-pin-total">{pins.length} pinned</span>
    </header>
    {!pins.length?<p className="work-pin-empty">Use Cite in reasoning on a recorded patient reply, examination or released report to bring it to your desk.</p>:
      <div className="work-pin-grid">{shown.map(item=><article key={item.id} className={"work-pin-card work-pin-"+item.kind} data-evidence-id={item.id} data-pin-kind={item.kind}>
        <div className="work-pin-meta"><GameIcon name={icon(item.kind)}/><span>{kinds[item.kind]}</span></div>
        <h4>{item.label}</h4>
        <p>{item.kind==="investigation"?"Released":"Recorded"} {clinicalTime(item.at_ms)} · {item.id.slice(-8)}</p>
        <PinnedPreview item={item}/>
        <div className="work-pin-actions">
          <button type="button" className="work-pin-open" aria-label={"Open source "+item.label+" "+item.id.slice(-8)}
            onClick={event=>{opener.current=event.currentTarget;setSourceId(item.id);}}>Open source</button>
          <button type="button" className="work-secondary work-pin-remove" aria-label={"Unpin "+item.label+" "+item.id.slice(-8)}
            onClick={()=>{change(item.id,false);requestAnimationFrame(()=>tray.current?.focus());}}>Unpin</button>
        </div>
      </article>)}</div>}
    {pins.length>6&&<button type="button" className="work-secondary work-pin-expand" onClick={()=>setExpanded(value=>!value)}
      aria-expanded={expanded}>{expanded?"Show first six pinned":("Show all "+pins.length+" pinned")}</button>}
    {source&&<PinnedSourceDialog key={source.id} item={source} close={close}/>}
  </section>;
}
