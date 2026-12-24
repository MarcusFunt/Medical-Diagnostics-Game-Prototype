import React from "react";
import type { ClinicalEvidence, ClinicalVitals, Projection } from "./client.mjs";
import { WorkspaceClient } from "./client.mjs";
import { measurementHistory, scatterGeometry } from "./measurement-history.mjs";
import { debriefView } from "./debrief-view.mjs";

export function clinicalTime(ms: number) {
  if (ms < 60000) return (ms / 1000).toFixed(1) + " s";
  const minutes = Math.floor(ms / 60000), hours = Math.floor(minutes / 60);
  return hours ? hours + " h" + (minutes % 60 ? " " + minutes % 60 + " min" : "") : minutes + " min";
}

function Vitals({ value }: { value: ClinicalVitals }) {
  const values = [
    ["Temperature", value.temperature_c + " °C"], ["Respiratory rate", value.respiratory_rate + " /min"],
    ["SpO₂", value.spo2_percent + "%"], ["Pulse", value.heart_rate + " /min"],
    ["Blood pressure", value.blood_pressure + " mmHg"],
  ];
  return <dl className="work-review-details">{values.map(([label, reading]) =>
    <React.Fragment key={label}><dt>{label}</dt><dd>{reading}</dd></React.Fragment>)}</dl>;
}

export function ClinicalOverview({ projection, navigate }: {
  projection: Projection; navigate: (section: "interview" | "examinations" | "investigations" | "reasoning") => void;
}) {
  const c = projection.data.clinical!;
  return <>
    <section className="work-card"><h2>Presenting patient</h2>
      <p><strong>{c.presentation.chief_complaint}</strong></p>
      <p>{c.presentation.age} years · {c.presentation.sex} · {c.presentation.setting}</p>
      <h3>Current observations</h3><Vitals value={c.current_vitals} />
      <p className="work-muted">Fictional teaching encounter. Findings and results share a versioned case model.</p>
      {c.presentation.practice_version && projection.status === "active" &&
        <p className="work-muted">{c.presentation.practice_version === "mixed-practice/7"
          ? "Mixed-case practice. The family is withheld until feedback; the assessment menu is shared. Some requests may not be modeled."
          : "Mixed-case practice. The family is withheld until feedback; available tests remain model-specific."}</p>}
      {["mixed-practice/2","mixed-practice/3","mixed-practice/4","mixed-practice/5","mixed-practice/6","mixed-practice/7"].includes(c.presentation.practice_version ?? "") &&
        <p className="work-muted">Laboratory variation is fictional and bounded; repeat results may differ.</p>}
    </section>
    <section className="work-card"><h2>Assess the patient</h2>
      <div className="work-actions">
        <button onClick={() => navigate("interview")}>Interview</button>
        <button onClick={() => navigate("examinations")}>Examine</button>
        <button onClick={() => navigate("investigations")}>Investigate</button>
        <button onClick={() => navigate("reasoning")}>Prepare diagnosis</button>
      </div>
      <p>{c.evidence.length} recorded evidence items · {c.orders.filter(o => ["ordered", "processing"].includes(o.status)).length} pending investigations</p>
    </section>
  </>;
}

export function ClinicalEvidenceCard({ item, client }: { item: ClinicalEvidence; client?: WorkspaceClient }) {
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
    {item.body.measurements && <table><thead><tr><th>Measurement</th><th>Result</th><th>{item.body.collection_context?.kind === "historical_chart" ? "Record" : "Reference"}</th></tr></thead>
      <tbody>{item.body.measurements.map(m => <tr key={m.name}><th scope="row">{m.name}</th>
        <td>{m.value} {m.unit}</td><td>{m.reference}{item.body.collection_context?.kind === "historical_chart" ? "" : " " + m.unit}</td></tr>)}</tbody></table>}
    {item.body.qualitative && <table><thead><tr><th>Test</th><th>Result</th><th>Reference</th></tr></thead>
      <tbody>{item.body.qualitative.map(m => <tr key={m.name}><th scope="row">{m.name}</th>
        <td>{m.value}</td><td>{m.reference}</td></tr>)}</tbody></table>}
    {item.body.artifact && client && <button className="work-secondary" disabled={!client.canAct()}
      onClick={() => void client.inspectWaveform(item.body.artifact!.artifact_id)}>Inspect ECG waveform</button>}
    {item.body.notes?.map(note => <p className="work-muted" key={note}>{note}</p>)}
  </article>;
}

export function ClinicalExaminations({ projection, client }: { projection: Projection; client: WorkspaceClient }) {
  const c = projection.data.clinical!, disabled = !client.canAct() || projection.status !== "active";
  const exams = c.evidence.filter(e => e.kind === "examination");
  return <>
    <section className="work-card"><h2>Physical examination</h2>
      <p>Choose an examination to record the findings at the current clinical time.</p>
      {c.presentation.practice_version === "mixed-practice/7" && projection.status === "active" && <p className="work-muted">The same menu is offered across this practice format. An unmodeled examination records no findings.</p>}
      <ul className="work-list">{c.exams.map(exam => <li key={exam.id}><strong>{exam.label}</strong>
        <button disabled={disabled} onClick={() => void client.command("clinical_examine", { exam_id: exam.id })}>Examine</button>
      </li>)}</ul>
    </section>
    <section className="work-card"><h2>Recorded examinations</h2>
      {exams.length ? exams.map(e => <ClinicalEvidenceCard key={e.id} item={e} />) : <p>No examinations recorded.</p>}
    </section>
  </>;
}

function ClinicalMeasurementHistory({ projection }: { projection: Projection }) {
  const groups = measurementHistory(projection.data.clinical?.evidence, projection.elapsed_ms);
  const [selected, setSelected] = React.useState("");
  if (!groups.length) return null;
  const g = groups.find(x => x.key === selected) || groups[0];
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
  return <>
    <section className="work-card"><h2>Order investigations</h2>
      <p>Results are collected and released on the clinical clock. Advance time to receive them.</p>
      {c.presentation.practice_version === "mixed-practice/7" && projection.status === "active" && <p className="work-muted">The same menu is offered across this practice format. Unmodeled requests return no observation and must not be interpreted as normal results.</p>}
      <ul className="work-list">{c.investigations.map(test => {
        const pending = c.orders.some(o => o.test_id === test.id && ["ordered", "processing"].includes(o.status));
        return <li key={test.id}><strong>{test.label}</strong>
          <button disabled={disabled || pending} onClick={() =>
            void client.command("order_clinical_investigation", { test_id: test.id })}>Order</button></li>;
      })}</ul>
      <div className="work-actions" aria-label="Advance clinical time">
        {[["5 min", 300000], ["15 min", 900000], ["1 h", 3600000]].map(([label, duration]) =>
          <button key={label} className="work-secondary" disabled={disabled}
            onClick={() => void client.command("wait", { duration_ms: duration })}>Advance {label}</button>)}
      </div>
    </section>
    <section className="work-card"><h2>Investigation orders</h2>
      {c.orders.length ? <ul className="work-list">{c.orders.map(order =>
        <li key={order.order_id}><div><strong>{c.investigations.find(t => t.id === order.test_id)?.label || order.test_id}</strong>
          <small>{order.status} · expected {clinicalTime(order.release_at_ms)}</small></div></li>)}</ul> : <p>No orders.</p>}
    </section>
    <ClinicalMeasurementHistory projection={projection} />
    <section className="work-card"><h2>Released reports</h2>
      {c.evidence.some(e => e.kind === "investigation")
        ? c.evidence.filter(e => e.kind === "investigation").map(e => <ClinicalEvidenceCard key={e.id} item={e} client={client} />)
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
    <section className="work-card"><h2>Case feedback</h2>
      {view?.submitted && <><h3>Your submission</h3>
        <dl className="work-review-details"><dt>Leading diagnosis</dt><dd>{view.submitted.leading}</dd>
          {!!view.submitted.concurrent.length && <><dt>Concurrent diagnoses</dt><dd>{view.submitted.concurrent.join(", ")}</dd></>}
          {!!view.submitted.differential.length && <><dt>Ranked differential</dt><dd>{view.submitted.differential.join(", ")}</dd></>}
          {view.submitted.reasoning && <><dt>Written reasoning</dt><dd>{view.submitted.reasoning}</dd></>}</dl>
      </>}
      <h3>Reference diagnoses</h3><p>{d.reference_diagnoses.map(label).join(" and ")}</p>
      {d.reference_explanation.map(text => <p key={text}>{text}</p>)}
      <h3>Feedback dimensions</h3>
      <dl className="work-review-details">{view?.summary.map(item =>
        <React.Fragment key={item.key}><dt>{item.label}</dt><dd>{item.display}</dd></React.Fragment>)}</dl>
      {Object.entries(d.dimensions).map(([key, value]) => <details key={key}>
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
    </section>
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
