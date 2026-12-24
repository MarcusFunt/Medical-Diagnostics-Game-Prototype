import { useState } from "react";
import type { Projection } from "./client.mjs";
import { studyExport,studyMarkdown } from "./debrief-export.mjs";

export function StudyExportControls({projection}:{projection:Projection}) {
  const [message,setMessage]=useState("");
  if(projection.status!=="encounter_complete")return null;
  function download(format:"json"|"md"){
    try{
      const report=studyExport(projection),safeId=report.encounter.id.replace(/[^A-Za-z0-9._-]/g,"_").slice(0,80)||"encounter";
      const content=format==="json"?JSON.stringify(report,null,2)+"\n":studyMarkdown(report);
      const url=URL.createObjectURL(new Blob([content],{type:format==="json"?"application/json;charset=utf-8":"text/markdown;charset=utf-8"}));
      try{const a=document.createElement("a");a.href=url;a.download=`fictional-study-${safeId}.${format}`;document.body.appendChild(a);a.click();a.remove();}
      finally{window.setTimeout(()=>URL.revokeObjectURL(url),2000);}
      setMessage("Local study download started.");
    }catch(error){setMessage(error instanceof Error?error.message:"Study export is unavailable.");}
  }
  return <section className="work-study-export" aria-label="Local study export">
    <h3>Save this assessment for study</h3>
    <p className="work-muted">Download the completed fictional encounter, exact released observations, citations, feedback, and limitations. Files stay on this device. Referenced waveform binaries are not embedded.</p>
    <div className="work-actions"><button type="button" className="work-secondary" onClick={()=>download("md")}>Download study summary (Markdown)</button>
      <button type="button" className="work-secondary" onClick={()=>download("json")}>Download study evidence (JSON)</button></div>
    {message&&<p role="status">{message}</p>}
  </section>;
}
