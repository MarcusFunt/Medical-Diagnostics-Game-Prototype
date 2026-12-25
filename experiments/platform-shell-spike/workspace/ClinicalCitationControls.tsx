import { createContext, useContext } from "react";
import { MAX_CITATIONS } from "./citation-view.mjs";
import { GameIcon } from "./GameArtwork";

export interface CitationControls {
  cited: string[];
  eligible: ReadonlySet<string>;
  disabled: boolean;
  change: (id:string,checked:boolean)=>void;
}
export const ClinicalCitationContext=createContext<CitationControls|null>(null);

export function EvidenceCitationToggle({id,label}:{id:string,label:string}) {
  const citation=useContext(ClinicalCitationContext);
  if(!citation || !citation.eligible.has(id))return null;
  const selected=citation.cited.includes(id), full=!selected && citation.cited.length>=MAX_CITATIONS;
  return <div className="work-evidence-annotation">
    <button type="button" className="work-secondary" aria-pressed={selected}
      aria-label={`Cite ${label} ${id.slice(-8)}`} disabled={citation.disabled||full}
      onClick={()=>citation.change(id,!selected)}><span className="work-pin-toggle-icon"><GameIcon name="pin"/></span>{selected?"Cited in reasoning":"Cite in reasoning"}</button>
    {full&&<small>64 citations selected. Remove a citation to add another.</small>}
  </div>;
}
