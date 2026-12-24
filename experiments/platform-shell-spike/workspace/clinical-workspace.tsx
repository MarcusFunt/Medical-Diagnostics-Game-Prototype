import React from "react";
import type { ClinicalEvidence, ClinicalVitals, Projection } from "./client.mjs";
import { WorkspaceClient } from "./client.mjs";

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
        <p className="work-muted">Mixed-case practice. The family is withheld until feedback; available tests remain model-specific.</p>}
      {c.presentation.practice_version === "mixed-practice/2" &&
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
      <ul className="work-list">{c.exams.map(exam => <li key={exam.id}><strong>{exam.label}</strong>
        <button disabled={disabled} onClick={() => void client.command("clinical_examine", { exam_id: exam.id })}>Examine</button>
      </li>)}</ul>
    </section>
    <section className="work-card"><h2>Recorded examinations</h2>
      {exams.length ? exams.map(e => <ClinicalEvidenceCard key={e.id} item={e} />) : <p>No examinations recorded.</p>}
    </section>
  </>;
}

export function ClinicalInvestigations({ projection, client }: { projection: Projection; client: WorkspaceClient }) {
  const c = projection.data.clinical!, disabled = !client.canAct() || projection.status !== "active";
  return <>
    <section className="work-card"><h2>Order investigations</h2>
      <p>Results are collected and released on the clinical clock. Advance time to receive them.</p>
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
  const label = (id: string) => c.diagnosis_catalog.find(item => item.id === id)?.label || id;
  const human = (s: string) => s.replaceAll("_", " ");
  return <>
    <section className="work-card"><h2>Case feedback</h2>
      <h3>Reference diagnoses</h3><p>{d.reference_diagnoses.map(label).join(" and ")}</p>
      {d.reference_explanation.map(text => <p key={text}>{text}</p>)}
      <h3>Feedback dimensions</h3>
      <dl className="work-review-details">{Object.entries(d.dimensions).map(([key, value]) =>
        <React.Fragment key={key}><dt>{human(key)}</dt><dd>{human(value.status)}</dd></React.Fragment>)}</dl>
      {Object.entries(d.dimensions).map(([key, value]) => <details key={key}>
        <summary>{human(key)} details</summary>
        <dl className="work-review-details">{Object.entries(value).filter(([k]) => k !== "status").map(([k, v]) =>
          <React.Fragment key={k}><dt>{human(k)}</dt><dd>{Array.isArray(v)
            ? v.map(x => typeof x === "string" ? label(x) : String(x)).join(", ") || "None" : String(v)}</dd></React.Fragment>)}</dl>
      </details>)}
      <h3>Evidence considered</h3>
      {d.key_evidence.length ? <ul>{d.key_evidence.map(e => <li key={e.item_id}>
        {e.observation} · {e.item_id} · {e.cited ? "cited" : "not cited"}</li>)}</ul> : <p>No evidence was recorded.</p>}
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
