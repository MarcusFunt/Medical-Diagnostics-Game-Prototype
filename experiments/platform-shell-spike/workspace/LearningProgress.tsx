import type { ClinicalProgress } from "./client.mjs";
import { progressSegments } from "./learning-progress.mjs";
import { GameIcon } from "./GameArtwork";

type Props={summary:ClinicalProgress|null; refresh:()=>void; canRefresh:boolean};
const familyLabel=(id:string)=>id==="unknown"?"Unknown older family":
  id.replace(/^adult-/,"").replace(/-v(\d+)$/," (v$1)").replaceAll("-"," ");
const protocolLabel=(id:string)=>id==="focused"?"Focused assessments":
  id.startsWith("focused-judgment/")?`Focused ${id.split("/")[1]} judgment (v${id.split("/")[2]})`:
  id.replace("-"," ").replace("/"," v");
const label=(s:string)=>s.replaceAll("_"," ");

function MetricCard({title,counts,total}:{title:string;counts:Record<string,number>;total:number}){
  return <section className="work-progress-metric">
    <h3>{title}</h3>
    <svg className="work-progress-segments" viewBox="0 0 100 8" preserveAspectRatio="none" aria-hidden="true">
      {progressSegments(counts,total).map(({key,start,width})=><rect key={key} className={"work-progress-"+key} x={start} y="0" width={width} height="8"/>)}
    </svg>
    <dl>{Object.entries(counts).map(([key,value])=><div key={key} className="work-progress-count">
      <dt><span className={"work-progress-dot work-progress-"+key} aria-hidden="true"/>{label(key)}</dt><dd>{value}<span aria-hidden="true"> / {total}</span></dd>
    </div>)}</dl>
  </section>;
}
type Row=ClinicalProgress["by_family"][number];
function assessed(success:number,unassessed:number,total:number){
  const denominator=total-unassessed;
  return denominator===0?<span aria-label="Not assessed">Not assessed</span>:<>{success} / {denominator}</>;
}
function GroupTable({title,rows,display}:{title:string;rows:Row[];display:(s:string)=>string}){
  return <section className="work-card">
    <h2>{title}</h2>
    <div className="work-progress-scroll"><table className="work-progress-table">
      <thead><tr><th scope="col">Group</th><th scope="col">Completed</th><th scope="col">Correct</th>
        <th scope="col">Appropriate uncertainty</th><th scope="col">Evidence supported / assessed</th>
        <th scope="col">Core tests released / assessed</th></tr></thead>
      <tbody>{rows.map(row=><tr key={row.id}><th scope="row">{display(row.id)}</th>
        <td>{row.completed}</td><td>{row.diagnostic_accuracy.correct}</td>
        <td>{row.diagnostic_accuracy.appropriate_uncertainty}</td>
        <td>{assessed(row.evidence_binding.supported,row.evidence_binding.not_assessed,row.completed)}</td>
        <td>{assessed(row.test_selection.core_released,row.test_selection.not_assessed,row.completed)}</td></tr>)}</tbody>
    </table></div>
    {!rows.length&&<p>No completed assessments in this group yet.</p>}
  </section>;
}
export function LearningProgress({summary,refresh,canRefresh}:Props){
  if(!summary)return <section className="work-card"><h2>Learning summary unavailable</h2>
    <p>The local server did not provide a valid progress aggregate. Existing encounters are still available.</p>
    <button disabled={!canRefresh} onClick={refresh}>Refresh summary</button>
  </section>;
  const {overall,counts}=summary;
  return <>
    <section className="work-card">
      <div className="work-card-heading"><h2>Completed fictional assessments</h2>
        <button disabled={!canRefresh} onClick={refresh}>Refresh summary</button></div>
      <p className="work-muted">Only validated completed clinical encounters are scored. This is training feedback, not a measure of clinical competence.</p>
      <div className="work-progress-totals work-progress-overview">
        <div><span className="work-progress-emblem"><GameIcon name="progress"/></span><strong>{overall.completed}</strong><span>Completed</span></div>
        <div><span className="work-progress-emblem"><GameIcon name="overview"/></span><strong>{counts.active_clinical}</strong><span>Active</span></div>
        <div><span className="work-progress-emblem"><GameIcon name="library"/></span><strong>{counts.restore_blocked}</strong><span>Restore blocked</span></div>
      </div>
      {counts.restore_blocked>0&&<p className="work-muted">Restore-blocked encounters are unknown and excluded from scoring.</p>}
      <p className="work-muted">{counts.engineering} engineering fixture(s) excluded.</p>
      {overall.completed===0?<p>Finish a fictional clinical assessment to begin tracking learning progress.</p>:
        <div className="work-progress-grid">
          <MetricCard title="Reference accuracy" counts={overall.diagnostic_accuracy} total={overall.completed}/>
          <MetricCard title="Cited evidence" counts={overall.evidence_binding} total={overall.completed}/>
          <MetricCard title="Investigation coverage" counts={overall.test_selection} total={overall.completed}/>
        </div>}
      <p className="work-muted">Correct diagnosis, appropriate uncertainty, evidence sufficiency and workup coverage remain distinct. Older unavailable or noncomparable evidence and workup rubric dimensions are listed as not assessed; their saved feedback is unchanged. Group-table denominators exclude those unassessed encounters.</p>
    </section>
    <GroupTable title="By case family" rows={summary.by_family} display={familyLabel}/>
    <GroupTable title="By practice format" rows={summary.by_practice} display={protocolLabel}/>
  </>;
}
