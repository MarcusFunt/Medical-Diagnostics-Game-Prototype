import React, { useEffect, useMemo, useRef, useState, useSyncExternalStore } from "react";
import { createRoot } from "react-dom/client";
import { createMonitorPanel } from "../../playable-slice/monitor.mjs";
import { renderDebriefHtml } from "../../playable-slice/ui-model.mjs";
import { WorkspaceClient } from "./client.mjs";
import type { Projection, Snapshot } from "./client.mjs";
import { formatTime, investigations, previewPoints } from "./view-model.mjs";
import { WaveformViewer } from "./waveform-viewer";
import { PulseMonitorPreview } from "./pulse-monitor-preview";
import { VolumeViewer } from "./volume-viewer";
import { CineViewer } from "./cine-viewer";
import { SpirometryViewer } from "./spirometry-viewer";
import { DeveloperSandbox } from "./DeveloperSandbox";
import { ClinicalOverview, ClinicalExaminations, ClinicalInvestigations, ClinicalFeedback, clinicalTime } from "./clinical-workspace";
import { ClinicalCitationList } from "./ClinicalCitationList";
import { MAX_CITATIONS, updateCitations, updateReleasedCitation } from "./citation-view.mjs";
import { ClinicalCitationContext, EvidenceCitationToggle } from "./ClinicalCitationControls";
import { LearningProgress } from "./LearningProgress";
import { CaseLibrary } from "./CaseLibrary";
import { GameIcon, RoomArtwork } from "./GameArtwork";
import { DraftSession, IndexedDraftStore, draftKey, emptyDraft } from "./drafts.mjs";
import type { Draft, DraftSnapshot } from "./drafts.mjs";
import { makeReview, reviewIsCurrent, rememberReview, forgetReview, recoverReview } from "./submission-review.mjs";
import type { SubmissionReview } from "./submission-review.mjs";
import { trajectoryAtHorizon } from "./clinical-timeline.mjs";

type Section = "library" | "overview" | "interview" | "examinations" | "investigations" | "reasoning" | "progress" | "data-sources" | "developer";
const sections: { id: Section; label: string }[] = [
  { id: "library", label: "Case library" },
  { id: "overview", label: "Encounter" },
  { id: "interview", label: "Patient interview" },
  { id: "examinations", label: "Examinations" },
  { id: "investigations", label: "Investigations" },
  { id: "reasoning", label: "Reasoning" },
  { id: "progress", label: "Learning progress" },
  { id: "data-sources", label: "Data sources" },
  { id: "developer", label: "Developer sandbox" },
];
const client = new WorkspaceClient({
  fetcher: window.fetch.bind(window),
  storage: {
    getItem: key => window.sessionStorage.getItem(key),
    setItem: (key, value) => window.sessionStorage.setItem(key, value),
    removeItem: key => window.sessionStorage.removeItem(key),
  },
  uuid: () => crypto.randomUUID(),
});

function recoveryBlocked(state:Snapshot) {
  return state.issue === "restore_blocked" ||
    ["restore_blocked", "unsupported_model_version"].includes(state.projection?.status ?? "") ||
    ["restore_blocked", "unsupported_model_version"].includes(state.projection?.data.continuation_status ?? "");
}
function encounterKind(state:Snapshot) {
  return state.projection?.status === "unsupported_model_version" ? "Unsupported version" :
    recoveryBlocked(state)?"Restore blocked":!state.projection?"No encounter selected":
    state.projection.data.clinical?"Fictional clinical case":"Engineering fixture";
}
const navGroups = [
  { title: "Practice", ids: ["library", "progress"] },
  { title: "Patient chart", ids: ["overview", "interview", "examinations", "investigations", "reasoning"] },
  { title: "Workbench", ids: ["data-sources", "developer"] },
];


const shortNavLabels:Record<Section,string>={library:"Cases",progress:"Progress",overview:"Ward",interview:"History",examinations:"Exam",investigations:"Tests",reasoning:"Reason", "data-sources":"Sources",developer:"Tools"};

function Sidebar({ state, section, navigate }: {
  state: Snapshot; section: Section; navigate: (id: Section) => void;
}) {
  return <aside className="work-sidebar">
    <div className="work-brand"><span className="work-mark" aria-hidden="true">+</span>
      <div><strong>Medical Diagnostics</strong><small>Clinical workspace</small></div></div>
    <nav aria-label="Workspace sections" className="work-nav">
      {navGroups.map(group => <div className="work-nav-group" key={group.title}>
        <p className="work-nav-caption">{group.title}</p>
        {sections.filter(s => group.ids.includes(s.id)).map(s => <button key={s.id} aria-label={s.label} aria-current={section === s.id ? "page" : undefined}
        disabled={state.busy || state.phase !== "ready" ||
          (s.id !== "library" && s.id !== "overview" && s.id !== "developer" && s.id !== "data-sources" && s.id !== "progress" && !state.projection) ||
          (s.id === "examinations" && !state.projection?.data.clinical)} onClick={() => navigate(s.id)}>
          <span className="work-nav-icon" aria-hidden="true"><GameIcon name={s.id}/></span><span className="work-nav-label">{s.label}</span><span className="work-nav-short" aria-hidden="true">{shortNavLabels[s.id]}</span>
        </button>)}
      </div>)}
    </nav>
    <div className="work-side-group work-current-summary">
      <h2>Current encounter</h2>
      {state.projection ? <><strong>{encounterKind(state)}</strong>
        <small>{recoveryBlocked(state)?"Recovery required":state.projection.status.replaceAll("_"," ")} · revision {state.projection.revision}</small></>
        : <p>No encounter selected.</p>}
      <p>{state.sessions.length} saved encounter{state.sessions.length!==1?"s":""}</p>
    </div>
    <div className="work-side-group"><a href="/models/">Open model lab</a></div>
    <a className="work-legacy-link" href="/">Open existing player</a>
  </aside>;
}

// Render only the committed, player-safe presentation; never the hidden case model.
function PatientContext({ projection }: { projection: Projection }) {
  const c = projection.data.clinical!;
  const v = c.current_vitals;
  const pending = c.orders.filter(o => ["ordered", "processing"].includes(o.status)).length;
  return <section className="work-patient-context" aria-label="Current patient context">
    <div className="work-patient-identity"><span className="work-context-caption"><span className="work-context-beacon" aria-hidden="true"/>Current patient</span>
      <strong>{c.presentation.chief_complaint}</strong>
      <small>{c.presentation.age} years · {c.presentation.sex} · {c.presentation.setting}</small>
    </div>
    <dl className="work-context-vitals" aria-label="Committed current observations">
      <div><dt>Pulse</dt><dd>{v.heart_rate}<small> /min</small></dd></div>
      <div><dt>BP</dt><dd>{v.blood_pressure}<small> mmHg</small></dd></div>
      <div><dt>SpO₂</dt><dd>{v.spo2_percent}<small>%</small></dd></div>
      <div><dt>Resp.</dt><dd>{v.respiratory_rate}<small> /min</small></dd></div>
      <div><dt>Temp.</dt><dd>{v.temperature_c}<small> °C</small></dd></div>
    </dl>
    <div className="work-context-counts"><span>{c.evidence.length} recorded {c.evidence.length===1?"observation":"observations"}</span><span>{pending} pending {pending === 1 ? "investigation" : "investigations"}</span></div>
  </section>;
}

function DataSources({ state }: { state: Snapshot }) {
  return <section className="work-card"><h2>Biomedical data sources</h2>
    <p>Bundled derivatives can be ordered in a reference dataset encounter. Research references are links for evaluation.</p>
    <ul className="work-list">{state.referenceSources.map(source => <li key={source.id}>
      <div><strong>{source.title}</strong><small>{source.availability} · {source.rights}</small>
        <p>{source.scope}</p><small>{source.citation}</small>
        <a href={source.url} target="_blank" rel="noreferrer">Open source</a></div>
    </li>)}</ul>
    {!state.referenceSources.length && <p>Source catalog unavailable.</p>}
  </section>;
}

function Monitor({ projection }: { projection: Projection }) {
  const root = useRef<HTMLDivElement>(null);
  const panel = useRef<ReturnType<typeof createMonitorPanel> | null>(null);
  useEffect(() => {
    const element = root.current;
    if (!element) return;
    const find = (name: string) => element.querySelector<HTMLElement>("[data-monitor-" + name + "]")!;
    panel.current = createMonitorPanel({ panel: element, screen: find("screen"), values: find("values"),
      status: find("status"), measurements: find("measurements"), rendererStatus: find("renderer-status") });
    return () => { panel.current?.destroy(); panel.current = null; };
  }, []);
  useEffect(() => { if (panel.current) void panel.current.update(projection); }, [projection]);
  return <div ref={root} className="work-monitor" data-monitor-state="unavailable">
    <p data-monitor-status="" role="status">Checking monitor availability…</p>
    <dl data-monitor-values="" />
    <div data-monitor-screen="" className="work-monitor-screen monitor-pending" aria-hidden="true" />
    <p data-monitor-measurements="" />
    <p data-monitor-renderer-status="" className="work-sr-only" role="status" />
  </div>;
}

function Overview({ projection, navigate }: { projection: Projection | null; navigate: (id: Section) => void }) {
  if (projection?.data.clinical) return <ClinicalOverview projection={projection} navigate={navigate} />;
  if (!projection) return <section className="work-card">
    <h2>Choose an encounter</h2>
    <p>Open the case library to choose a fictional clinical assessment, engineering fixture or saved encounter.</p>
    <div className="work-actions"><button onClick={()=>navigate("library")}>Browse case library</button></div>
  </section>;
  const orders = projection.data.platform
    ? projection.data.platform.orders.map(order => [order.investigation_id, order] as const)
    : Object.entries(projection.data.orders || {});
  return <>
    <section className="work-card"><h2>Investigation status</h2>
      {orders.length ? <ul className="work-list">{orders.map(([id, order]) =>
        <li key={id}><strong>{id}</strong><span>{order.status}</span></li>)}</ul> : <p>No investigations ordered.</p>}
      <button className="work-secondary" onClick={() => navigate("investigations")}>Open investigations</button>
    </section>
  </>;
}

function Interview({ state, signIn }: { state: Snapshot; signIn: () => void }) {
  const [useModel, setUseModel] = useState(false);
  const p = state.projection;
  const clinical = !!p?.data.clinical;
  if (!p) return null;
  const active = p.status === "active" && p.data.continuation_status !== "restore_blocked";
  const history = p.data.dialogue_history || [];
  const locked = !client.canAct();
  return <div className="work-interview-layout">
    <section className="work-card work-interview-composer" aria-label="Patient interview">
      <h2>Patient interview</h2>
      {!!history.length && <a className="work-history-jump" href="#latest-patient-answer">Read latest response</a>}
      <div className="work-interview-scene"><RoomArtwork/><div><span className="work-context-caption">At the bedside</span><p className="work-muted">Patient statements are subjective reports from the fictional encounter.</p></div></div>
      {clinical && <p>Questions are answered from the patient’s case history.</p>}
      <p role="status">{state.auth.connected
        ? `Interview model configured${state.auth.model ? " · " + state.auth.model : ""}.`
        : state.auth.provider ? "The selected provider is not configured. Open the model lab to configure it."
          : clinical ? "Local interview available. Sign in to enable model-assisted question selection."
          : "Sign in to ask the patient. New responses are unavailable while disconnected."}</p>
      <div className="work-actions">
        {state.auth.provider ? <a href="/models/">Configure {state.auth.provider} in model lab</a> : state.auth.connected
          ? <button className="work-secondary" disabled={locked} onClick={() => void client.signOut()}>Disconnect interview</button>
          : <button className={clinical?"work-secondary":undefined} disabled={locked} onClick={signIn}>Sign in to interview</button>}
      </div>
      {!active && <p className="work-recovery">This encounter cannot accept new interview questions.</p>}
      <form className="work-form" onSubmit={event => { event.preventDefault(); void client.askPatient(clinical && useModel); }}>
        <fieldset disabled={locked || !active}>
          <label htmlFor="patient-question">Question for the patient</label>
          <textarea id="patient-question" rows={4} maxLength={clinical ? 2000 : 500} required
            aria-describedby="patient-question-help" value={state.interviewQuestion}
            onChange={event => client.setInterviewQuestion(event.target.value)} />
          <small id="patient-question-help">Up to {clinical ? 2000 : 500} characters · {state.interviewQuestion.length} / {clinical ? 2000 : 500}.
            {clinical ? " Ask several questions together. Up to 24 parts are supported." : ""} Draft saved in this tab.</small>
          {clinical && <label className="work-check-label"><input type="checkbox" checked={useModel} disabled={!state.auth.connected}
            onChange={event => setUseModel(event.target.checked)} /> Use connected model to interpret the question</label>}
          <button type="submit" disabled={((!clinical || useModel) && !state.auth.connected) || state.interviewDraftError || !state.interviewQuestion.trim()}>
            Ask patient
          </button>
        </fieldset>
      </form>
      {state.interviewDraftError && <div className="work-recovery" role="alert">
        <p>The question draft could not be saved in this tab.</p>
        <button className="work-secondary" disabled={locked} onClick={() => client.setInterviewQuestion(state.interviewQuestion)}>
          Retry saving question
        </button>
      </div>}
      {state.interviewIssue && <p className="work-recovery" role="alert">{state.interviewIssue}</p>}
    </section>
    <section className="work-card work-transcript" aria-label="Interview history">
      <div className="work-card-heading"><h2>Interview history</h2><span className="work-transcript-count">{history.length} {history.length===1?"turn":"turns"}</span></div>
      {history.length ? <ol className="work-interview-history" aria-live="polite" aria-relevant="additions">{history.map((turn, index) =>
        <li key={index}><div className="work-chat-question"><p className="work-speaker"><span className="work-speaker-emblem"><GameIcon name="examinations"/></span><strong>Question</strong> · {formatTime(turn.at_ms)}</p>
          <p className="work-interview-text">{turn.question}</p></div>
          <div className="work-chat-answer" id={index===history.length-1?"latest-patient-answer":undefined} tabIndex={index===history.length-1?-1:undefined}><p className="work-speaker"><span className="work-speaker-emblem"><GameIcon name="interview"/></span><strong>Patient · subjective report</strong></p>
          <p className="work-interview-text">{turn.answer}</p>
          {turn.evidence_id&&<EvidenceCitationToggle id={turn.evidence_id} label="Patient report"/>}</div>
        </li>)}</ol> : <div className="work-empty-transcript"><p>No patient responses have been recorded.</p><p className="work-muted">Ask a question to begin. Patient reports remain distinct from examination findings and test results.</p></div>}
    </section>
  </div>;
}

function Investigations({ state }: { state: Snapshot }) {
  const p = state.projection;
  if (!p) return null;
  if (p.data.clinical) return <>
    <ClinicalInvestigations projection={p} client={client} />
    {state.artifact?.waveform && <section className="work-card" aria-label="Released clinical waveform">
      <div className="work-card-heading"><h2>Released ECG waveform</h2>
        <button className="work-secondary" onClick={() => client.closeArtifact()}>Close result</button></div>
      <WaveformViewer key={state.artifact.item} waveform={state.artifact.waveform} />
    </section>}
  </>;
  if (p.data.platform) return <PlatformInvestigations state={state} />;
  const active = p.status === "active" && p.data.continuation_status !== "restore_blocked";
  const disabled = !client.canAct() || !active;
  const orders = p.data.orders || {};
  const artifact = state.artifact;
  const points = artifact ? previewPoints(artifact.data) : null;
  const advance = (duration_ms: number) => { void client.command("wait", { duration_ms }); };
  return <>
    <section className="work-card"><h2>Order investigations</h2>
      <p className="work-muted">These two investigations are engineering fixtures.</p>
      <ul className="work-list">{Object.entries(investigations).map(([id, info]) =>
        <li key={id}><div><strong>{info.label}</strong><small>Fixture {id}</small></div>
          <button disabled={disabled || !!orders[id]} onClick={() =>
            void client.command("order_tests", { items: [{ item_id: id, kind: info.kind }] })}>Order {id}</button>
        </li>)}</ul>
      <div className="work-actions" aria-label="Advance clinical time">
        <button className="work-secondary" disabled={disabled} onClick={() => advance(1000)}>Advance 1 s</button>
        <button className="work-secondary" disabled={disabled} onClick={() => advance(5000)}>Advance 5 s</button>
        <button className="work-secondary" disabled={disabled || p.elapsed_ms >= 9000}
          onClick={() => advance(9000 - p.elapsed_ms)}>Advance to 9 s</button>
      </div>
    </section>
    <section className="work-card"><h2>Ordered results</h2>
      {Object.keys(orders).length ? <ul className="work-list">{Object.entries(orders).map(([id, order]) =>
        <li key={id}><div><strong>{id}</strong><small>{order.status}</small></div>
          {p.data.released_results?.[id] && <button className="work-secondary" disabled={!client.canAct()}
            onClick={() => void client.inspect(id)}>Inspect {id}</button>}</li>)}</ul> : <p>No results yet.</p>}
    </section>
    {artifact && <section className="work-card" aria-label="Released result">
      <div className="work-card-heading"><h2>Result {artifact.item}</h2>
        <button className="work-secondary" onClick={() => client.closeArtifact()}>Close result</button></div>
      {points && <figure className="work-plot">
        <svg viewBox="0 0 600 120" role="img" aria-label="Synthetic sample preview, normalized scale">
          <polyline points={points} />
        </svg><figcaption>Normalized sample preview · no clinical scale</figcaption></figure>}
      <p className="work-result-text">{artifact.text}</p>
    </section>}
  </>;
}

function PulseLaboratory({ state }: { state: Snapshot }) {
  const projection = state.projection, lab = projection?.data.laboratory;
  if (!projection || !lab) return null;
  const disabled = !client.canAct() || projection.status !== "active" || !lab.available;
  const labels: Record<string, string> = {
    "blood-ph": "Blood pH", hematocrit: "Hematocrit", "red-blood-cells": "Red blood cells",
    "white-blood-cells": "White blood cells", "urea-nitrogen": "Urea nitrogen",
    glucose: "Glucose", creatinine: "Creatinine", hemoglobin: "Hemoglobin",
    sodium: "Sodium", potassium: "Potassium", chloride: "Chloride", bicarbonate: "Bicarbonate",
    albumin: "Albumin", "total-protein": "Total protein", "oxygen-saturation": "Oxygen saturation",
    "arterial-oxygen-pressure": "Arterial oxygen pressure", "arterial-carbon-dioxide-pressure": "Arterial carbon dioxide pressure",
    "systolic-pressure": "Systolic pressure", "diastolic-pressure": "Diastolic pressure",
    "mean-arterial-pressure": "Mean arterial pressure", "cardiac-output": "Cardiac output",
    "ejection-fraction": "Ejection fraction", "end-tidal-co2": "End-tidal CO₂",
  };
  return <section className="work-card">
    <h2>Pulse laboratory</h2>
    <p className="work-muted">Bounded engineering measurements from the pinned Pulse runtime. No clinical reference intervals or interpretation are supplied.</p>
    <div className="work-actions">{(lab.panels || [{ id: lab.panel_id, label: "Pulse laboratory panel" }]).map(panel =>
      <button key={panel.id} disabled={disabled} onClick={() => void client.command("order_pulse_laboratory", {
        order_id: "lab-" + crypto.randomUUID(), panel_id: panel.id,
      })}>Order {panel.label}</button>)}</div>
    {!lab.available && <p role="status">Laboratory ordering is unavailable for this encounter.</p>}
    {lab.orders.length ? lab.orders.map(order => <article key={order.order_id} className="work-lab-result">
      <h3>{lab.panels?.find(panel => panel.id === order.panel_id)?.label || "Laboratory panel"} · {order.status}</h3>
      <p>Ordered {formatTime(order.ordered_at_ms)}</p>
      {order.status === "released" && order.observations && <>
        <p>Source {formatTime(order.source_time_ms)} · released {formatTime(order.released_at_ms)} · revision {order.source_revision}</p>
        <div className="work-table-scroll"><table><thead><tr><th>Measurement</th><th>Value</th><th>Unit</th></tr></thead>
          <tbody>{order.observations.map(item => <tr key={item.code}>
            <th scope="row">{labels[item.code] || item.code}</th>
            <td>{item.status === "available" && item.value !== null ?
              new Intl.NumberFormat(undefined, { maximumSignificantDigits: 7 }).format(item.value) : "Unavailable"}</td>
            <td>{item.unit}</td>
          </tr>)}</tbody></table></div>
        <details><summary>Measurement provenance</summary><p>{order.adapter_version} · Pulse {order.engine_pin}</p>
          <p className="work-checksum">SHA-256 {order.sha256}</p></details>
      </>}
    </article>) : <p>No laboratory panels ordered.</p>}
  </section>;
}

function PulseTraces({ state }: { state: Snapshot }) {
  const p = state.projection, traces = p?.data.pulse_investigations;
  if (!p || !traces) return null;
  const disabled = !client.canAct() || !traces.available;
  return <>
    <section className="work-card">
      <h2>Pulse waveform investigations</h2>
      <p className="work-muted">Native Pulse engineering output
        {traces.condition ? " · " + traces.condition.label : ""}. Recordings contain four seconds of model samples.</p>
      <p className="work-muted">The Doppler velocity estimate divides left-heart outflow by an assumed 3 cm²
        cross-sectional area. It has no ultrasound image, beam angle or spectral information.</p>
      <div className="work-actions">{traces.traces.map(trace =>
        <button key={trace.id} disabled={disabled} onClick={() => void client.command("order_pulse_trace", {
          order_id: "trace-" + crypto.randomUUID(), trace_id: trace.id,
        })}>Order {trace.label}</button>)}</div>
      <div className="work-actions"><button className="work-secondary" disabled={disabled}
        onClick={() => void client.command("wait", { duration_ms: 5000 })}>Advance Pulse 5 s</button></div>
      {!traces.available && <p role="status">Pulse waveform ordering is unavailable.</p>}
      {traces.orders.length ? <ul className="work-list">{traces.orders.map(order => <li key={order.order_id}>
        <div><strong>{traces.traces.find(t => t.id === order.trace_id)?.label || order.trace_id}</strong>
          <small>{order.status} · {formatTime(order.ordered_at_ms)}</small></div>
        {order.status === "released" && order.artifact &&
          <button className="work-secondary" disabled={!client.canAct()}
            onClick={() => void client.inspectWaveform(order.artifact!.artifact_id)}>Inspect Pulse waveform</button>}
      </li>)}</ul> : <p>No Pulse recordings ordered.</p>}
    </section>
    {!p.data.platform && state.artifact?.waveform && <section className="work-card" aria-label="Released result">
      <div className="work-card-heading"><h2>Released waveform</h2>
        <button className="work-secondary" onClick={() => client.closeArtifact()}>Close result</button></div>
      <WaveformViewer key={state.artifact.item} waveform={state.artifact.waveform} />
    </section>}
  </>;
}

function PlatformInvestigations({ state }: { state: Snapshot }) {
  const p = state.projection!, platform = p.data.platform!;
  const disabled = !client.canAct() || p.status !== "active";
  return <>
    <section className="work-card"><h2>Provider investigations</h2>
      <p className="work-muted">{p.data.platform_configuration === "ptb-xl-1"
        ? "Independent PTB-XL recordings. These records have no validated mapping to the simulated patient."
        : p.data.platform_configuration === "reference-data-1"
        ? "Public simulated reference data. Results appear after collection, processing and release."
        : "Fictional engineering data. Results appear after collection, processing and release."}</p>
      <ul className="work-list">{state.platformCatalog.filter(definition =>
        (definition.configuration_id || "waveform-1") === (p.data.platform_configuration || "waveform-1")
      ).map(definition =>
        <li key={definition.investigation_id + ":" + definition.version}>
          <div><strong>{definition.label}</strong><small>{definition.investigation_id} · v{definition.version}</small></div>
          <button disabled={disabled} onClick={() => void client.command("order_platform_investigation", {
            order_id: "order-" + crypto.randomUUID(), investigation_id: definition.investigation_id, version: definition.version,
          })}>Order {definition.investigation_id}</button>
        </li>)}</ul>
      <div className="work-actions" aria-label="Advance clinical time">
        <button className="work-secondary" disabled={disabled} onClick={() => void client.command("wait", { duration_ms: 1000 })}>Advance 1 s</button>
        <button className="work-secondary" disabled={disabled} onClick={() => void client.command("wait", { duration_ms: 5000 })}>Advance 5 s</button>
        {["waveform-adapters-1", "reference-data-1", "ptb-xl-1"].includes(p.data.platform_configuration || "") &&
          <button className="work-secondary" disabled={disabled} onClick={() => void client.command("wait", { duration_ms: 10000 })}>Advance 10 s</button>}
      </div>
    </section>
    <section className="work-card"><h2>Ordered results</h2>
      {platform.orders.length ? <ul className="work-list">{platform.orders.map(order =>
        <li key={order.order_id}><div><strong>{order.investigation_id}</strong><small>{order.status}</small>
          {order.observation_ids?.map(id => {
            const observation = platform.observations.find(item => item.observation_id === id);
            return observation && <p key={id}>{observation.code.code} · {observation.value ?? "Unavailable"} {observation.unit}</p>;
          })}
        </div><div className="work-actions">{order.artifact_ids?.map(id =>
          <button key={id} className="work-secondary" disabled={!client.canAct()}
            onClick={() => {
              const format = platform.artifacts.find(a => a.artifact_id === id)?.format;
              void (format === "u16le-volume" ? client.inspectVolume(id) :
                format === "u16le-cine" ? client.inspectCine(id) : client.inspectWaveform(id));
            }}>Inspect {order.investigation_id}</button>)}</div>
        </li>)}</ul> : <p>No provider investigations ordered.</p>}
    </section>
    {state.artifact?.volume && <section className="work-card" aria-label="Released image stack">
      <div className="work-card-heading"><h2>Released image stack</h2>
        <button className="work-secondary" onClick={() => client.closeArtifact()}>Close result</button></div>
      <VolumeViewer key={state.artifact.item} volume={state.artifact.volume} />
    </section>}
    {state.artifact?.cine && <section className="work-card" aria-label="Released cine">
      <div className="work-card-heading"><h2>Released cine</h2>
        <button className="work-secondary" onClick={() => client.closeArtifact()}>Close result</button></div>
      <CineViewer key={state.artifact.item} cine={state.artifact.cine} />
    </section>}
    {state.artifact?.waveform && <section className="work-card" aria-label="Released result">
      <div className="work-card-heading"><h2>Released waveform</h2>
        <button className="work-secondary" onClick={() => client.closeArtifact()}>Close result</button></div>
      {p.data.platform_configuration === "ptb-xl-1" && <p className="work-muted">
        PTB-XL 1.0.3 · independent recorded ECG · CC BY 4.0 ·
        {" "}<a href="https://physionet.org/content/ptb-xl/1.0.3/" target="_blank" rel="noreferrer">Source and attribution</a>
      </p>}
      {state.artifact.waveform.manifest.modality === "spirometry" && <SpirometryViewer waveform={state.artifact.waveform} />}
      <WaveformViewer key={state.artifact.item} waveform={state.artifact.waveform} />
    </section>}
  </>;
}

const draftStore = new IndexedDraftStore();
const journal = {
  getItem: (key: string) => window.sessionStorage.getItem(key),
  setItem: (key: string, value: string) => window.sessionStorage.setItem(key, value),
  removeItem: (key: string) => window.sessionStorage.removeItem(key),
};
const emptySnapshot: DraftSnapshot = { status: "loading", draft: emptyDraft(), revision: 0,
  conflicts: [], submitted: false, error: "" };
const noSubscribe = () => () => {};
const noDraft = () => emptySnapshot;

function submittedDraft(p: Projection): Draft | undefined {
  const value = p.data.submission;
  if (!value || typeof value !== "object") return undefined;
  const submission = value as Record<string, unknown>, differential = submission.differential;
  if (typeof submission.leading_diagnosis !== "string" || !Array.isArray(differential) ||
      !differential.every(item => typeof item === "string")) return undefined;
  const cited = submission.cited_evidence_ids || submission.cited_artifact_ids;
  const concurrent = submission.concurrent_diagnoses;
  return { leading: submission.leading_diagnosis,
    ...(Array.isArray(concurrent) && typeof concurrent[0] === "string" ? { concurrent: concurrent[0] } : {}),
    ...(Array.isArray(concurrent) && typeof concurrent[1] === "string" ? { concurrent2: concurrent[1] } : {}),
    alternative: differential.find(item => item !== submission.leading_diagnosis) || "",
    reasoning: typeof submission.reasoning === "string" ? submission.reasoning : "",
    cited: Array.isArray(cited) && cited.every(item => typeof item === "string") ? cited : [] };
}

function DraftRecovery({ session, view }: { session: DraftSession | null; view: DraftSnapshot }) {
  if (!session) return null;
  const reset = () => {
    if (window.confirm("Delete all local drafts and conflicting copies for this encounter? This cannot be undone."))
      void session.reset();
  };
  return <section className="work-draft-state" aria-label="Draft storage">
    <p role="status" aria-live="polite">{
      view.status === "loading" ? "Loading draft…" :
      view.status === "saving" ? "Saving draft…" :
      view.status === "conflict" ? "Draft conflict" :
      view.status === "error" ? "Draft storage needs attention" :
      view.status === "submitted" ? "Submitted draft saved" :
      view.revision ? "Draft saved" : "Draft ready"
    }</p>
    {view.error && <p role="alert">{view.error}</p>}
    {view.status === "error" && <div className="work-actions">
      <button className="work-secondary" onClick={() => void session.retry()}>Retry draft storage</button>
      <button className="work-secondary" onClick={reset}>Reset local drafts</button>
    </div>}
    {view.status === "error" && session.hasUnsavedChanges() && <details open>
      <summary>Unsaved draft for recovery</summary>
      <p>Copy these fields before leaving if storage cannot be restored.</p><DraftSummary draft={view.draft} />
    </details>}
    {view.status === "conflict" && <div className="work-conflicts">
      <h2>Draft conflict</h2>
      <p>A local draft differs from the saved or submitted version. Both copies are retained until you choose.</p>
      <details><summary>Current saved draft</summary><DraftSummary draft={view.draft} /></details>
      {view.conflicts.map((conflict, index) => <div className="work-conflict" key={conflict.id}>
        <h3>Conflicting draft {index + 1}</h3><DraftSummary draft={conflict.draft} />
        <div className="work-actions">
          {!view.submitted && <button className="work-secondary" onClick={() => void session.resolve(conflict.id, true)}>Keep conflicting draft</button>}
          <button className="work-secondary" onClick={() => void session.resolve(conflict.id, false)}>Use saved draft</button>
        </div>
      </div>)}
    </div>}
  </section>;
}
function DraftSummary({ draft, diagnoses = [] }: { draft: Draft; diagnoses?: { id: string; label: string }[] }) {
  const label = (id?: string) => diagnoses.find(item => item.id === id)?.label || id || "None";
  return <dl className="work-review-details">
    <dt>Leading diagnosis</dt><dd>{label(draft.leading)}</dd>
    <dt>Alternative diagnosis</dt><dd>{label(draft.alternative)}</dd>
    {draft.concurrent && <><dt>Concurrent diagnosis</dt><dd>{label(draft.concurrent)}</dd></>}
    {draft.concurrent2 && <><dt>Additional condition</dt><dd>{label(draft.concurrent2)}</dd></>}
    <dt>Reasoning</dt><dd>{draft.reasoning || "None"}</dd>
    <dt>Cited evidence</dt><dd>{draft.cited.length ? draft.cited.join(", ") : "None"}</dd>
  </dl>;
}

function Reasoning({ state, view, session, startReview, error, busy }: {
  state: Snapshot; view: DraftSnapshot; session: DraftSession | null;
  startReview: () => void; error: string; busy: boolean;
}) {
  const p = state.projection;
  if (!p) return null;
  if (p.status === "encounter_complete" && p.data.clinical) return <ClinicalFeedback projection={p} client={client} />;
  if (p.status === "encounter_complete") {
    return <section className="work-card" onSubmit={event => {
      if (!(event.target instanceof HTMLFormElement) || event.target.id !== "review-form") return;
      event.preventDefault();
      const fields = new FormData(event.target);
      void client.command("review_case", { rating: Number(fields.get("rating")), comment: String(fields.get("comment") || "") });
    }} onClick={event => {
      if (event.target instanceof Element && event.target.closest("#skip-review")) void client.command("skip_review", {});
    }}>
      <h2>Encounter debrief</h2>
      <fieldset disabled={!client.canAct()} className="work-debrief"
        dangerouslySetInnerHTML={{ __html: renderDebriefHtml(p.data, p.elapsed_ms) }} />
    </section>;
  }
  const draft = view.draft;
  const disabled = !session || !client.canAct() || busy || p.status !== "active" ||
    p.data.continuation_status === "restore_blocked" || !["ready", "saving"].includes(view.status);
  const edit = (value: Draft) => { session?.edit(value); };
  const clinical = p.data.clinical;
  const labels = clinical?.diagnosis_catalog || [{ id: "DX-A", label: "DX-A" }, { id: "DX-B", label: "DX-B" }];
  const deferralId="unresolved_assessment";
  const deferring=draft.leading===deferralId;
  const specificLabels=labels.filter(item=>item.id!==deferralId);
  const released = [
    ...(clinical?.evidence.map(item => ({ id: item.id, label: item.label, orderId: item.id })) || []),
    ...(p.data.platform?.orders.filter(order => order.status === "released")
      .flatMap(order => (order.artifact_ids || []).map(id => ({ id, label: order.investigation_id, orderId: order.order_id }))) || []),
    ...(p.data.pulse_investigations?.orders.filter(order => order.status === "released" && order.artifact)
      .map(order => ({ id: order.artifact!.artifact_id, label: order.trace_id, orderId: order.order_id })) || []),
  ];
  const missing = draft.cited.filter(id => !released.some(item => item.id === id));
  return <section className="work-card"><h2>Prepare a diagnosis</h2>
    {clinical && <div className="work-reason-jumps"><a className="work-diagnosis-jump" href="#diagnosis-fields">Jump to diagnosis fields</a>{draft.cited.length>0&&<a className="work-pinned-jump" href="#pinned-evidence">Jump to pinned evidence</a>}</div>}
    {clinical&&<section className="work-desk-banner" aria-label="Reasoning desk"><RoomArtwork variant="desk"/>
      <div><span className="work-hero-kicker">Clinical desk / Case review</span><p>Connect observations to your differential. Only evidence you have recorded is available for citation.</p></div>
    </section>}
    <p className="work-muted">{clinical ? "Choose a leading diagnosis, up to two concurrent conditions and the evidence supporting your reasoning."
      : "The current fixture uses fictional labels only."}</p>
    {labels.some(item=>item.id===deferralId)&&<p className="work-muted">
      In judgment practice, you can defer a specific diagnosis; choosing this option clears the alternative and concurrent diagnoses. It is not a guess: cite the completed core investigations, offered examinations and grounded patient-history reports. Deferral is credited only when the available evidence does not support a modeled conclusion.
    </p>}
    <form className={clinical?"work-form work-reasoning-form":"work-form"} onSubmit={event => { event.preventDefault(); startReview(); }}>
      <fieldset className={clinical?"work-reasoning-grid":undefined} disabled={disabled}>
        {(clinical || p.data.platform || p.data.pulse_investigations) && <fieldset className="work-evidence"><legend>{clinical ? "Recorded clinical evidence" : "Released artifact evidence"}</legend>
          {clinical && <ClinicalCitationList key={p.target_id} items={clinical.evidence} cited={draft.cited}
            change={(id,checked)=>edit({...draft,cited:updateCitations(draft.cited,id,checked)})}/>}
          {released.filter(item=>!clinical?.evidence.some(e=>e.id===item.id)).map(({ id, label, orderId }, index) =>
            <label key={id}><input type="checkbox" checked={draft.cited.includes(id)} disabled={!draft.cited.includes(id)&&draft.cited.length>=MAX_CITATIONS} onChange={event =>
              edit({ ...draft, cited:updateCitations(draft.cited,id,event.target.checked) })} />
              Cite {label} {index ? "(" + (index + 1) + ") " : ""}· {orderId.slice(-8)}
            </label>)}
          {!clinical && released.length>0&&<p className="work-muted">Submission limit: {draft.cited.length} / {MAX_CITATIONS} citations selected.</p>}
          {!clinical && draft.cited.length>=MAX_CITATIONS&&<p role="status">Citation limit reached. Remove an existing citation before adding another.</p>}
          {!clinical && !released.length && <p>No artifact has been released.</p>}
          {missing.map(id => <label key={id}><input type="checkbox" checked onChange={() =>
            edit({ ...draft, cited: draft.cited.filter(value => value !== id) })} />Remove unavailable evidence {id}</label>)}
        </fieldset>}
        <div className="work-diagnosis-fields" id="diagnosis-fields" tabIndex={-1}>
        {clinical && <h3>Diagnosis and reasoning</h3>}
        <label>Leading diagnosis<select required value={draft.leading}
          onChange={event => edit(event.target.value===deferralId
            ? {...draft,leading:deferralId,alternative:"",concurrent:"",concurrent2:""}
            : {...draft,leading:event.target.value})}>
          <option value="">Select a diagnosis</option>{labels.map(item => <option key={item.id} value={item.id}
            disabled={item.id === draft.alternative || item.id === draft.concurrent || item.id === draft.concurrent2}>{item.label}</option>)}
        </select></label>
        <label>Alternative diagnosis<select disabled={deferring} value={draft.alternative}
          onChange={event => edit({ ...draft, alternative: event.target.value })}>
          <option value="">None</option>{specificLabels.map(item => <option key={item.id} value={item.id}
            disabled={item.id === draft.leading || item.id === draft.concurrent || item.id === draft.concurrent2}>{item.label}</option>)}
        </select></label>
        {clinical && <label>Concurrent diagnosis<select disabled={deferring} value={draft.concurrent || ""}
          onChange={event => {
            const value = event.target.value;
            edit(value ? { ...draft, concurrent: value } : { ...draft, concurrent: draft.concurrent2 || "", concurrent2: "" });
          }}>
          <option value="">None</option>{specificLabels.map(item => <option key={item.id} value={item.id}
            disabled={item.id === draft.leading || item.id === draft.alternative || item.id === draft.concurrent2}>{item.label}</option>)}
        </select></label>}
        {clinical && <label>Additional condition<select disabled={deferring||!draft.concurrent} value={draft.concurrent2 || ""}
          onChange={event => edit({ ...draft, concurrent2: event.target.value })}>
          <option value="">None</option>{specificLabels.map(item => <option key={item.id} value={item.id}
            disabled={item.id === draft.leading || item.id === draft.alternative || item.id === draft.concurrent}>{item.label}</option>)}
        </select></label>}
        <div className="work-field"><label htmlFor="draft-reasoning">Reasoning</label>
          <textarea id="draft-reasoning" rows={4} maxLength={1200} value={draft.reasoning}
            onChange={event => edit({ ...draft, reasoning: event.target.value })} /></div>
        {error && <p role="alert">{error}</p>}
        <button type="submit">Review submission</button>
        </div>
      </fieldset>
    </form>
  </section>;
}

function ReviewScreen({ review, current, busy, error, back, again, confirm, diagnoses }: {
  review: SubmissionReview; current: boolean; busy: boolean; error: string; diagnoses?: { id: string; label: string }[];
  back: () => void; again: () => void; confirm: () => void;
}) {
  return <section className="work-card"><h2>Review submission</h2>
    <p className="work-muted">Encounter revision {review.binding.revision} · {formatTime(review.elapsedMs)}</p>
    <DraftSummary draft={review.draft} diagnoses={diagnoses} />
    <h3>Evidence to cite</h3>
    {review.evidence.length ? <ul className="work-list">{review.evidence.map(item =>
      <li key={item.id}><div><strong>{item.label}</strong><small>{item.id}</small>
        <small>{item.historicalDaysBefore === undefined ? "Acquired " : "Chart checked "}{item.acquiredAt === null ? "unknown" : formatTime(item.acquiredAt)} · Released {item.releasedAt === null ? "unknown" : formatTime(item.releasedAt)}</small>
        {item.historicalDaysBefore !== undefined && <small>{item.historicalDaysBefore === null
          ? "Prior result unavailable." : `Historical sample ${item.historicalDaysBefore} days before this encounter.`}</small>}
        {item.checksum && <small className="work-checksum">SHA-256 {item.checksum}</small>}</div></li>)}</ul> : <p>No evidence selected.</p>}
    {!!review.automaticEvidence.length && <><h3>Released fixture results</h3>
      <p>These results are included automatically by the authority.</p>
      <ul>{review.automaticEvidence.map(item => <li key={item.id}>{item.id}</li>)}</ul></>}
    {!!review.laboratoryEvidence.length && <><h3>Released Pulse laboratory evidence</h3>
      <p>These panels are included automatically with the submission.</p>
      <ul>{review.laboratoryEvidence.map(item => <li key={item.id}>{item.id} ·
        {" "}{formatTime(item.sourceAt)} · released {formatTime(item.releasedAt)}
        <small className="work-checksum">SHA-256 {item.checksum}</small></li>)}</ul></>}
    <h3>Outstanding investigations</h3>
    {review.outstanding.length ? <><p>Submission closes these investigations.</p>
      <ul>{review.outstanding.map(item => <li key={item.id}>{item.label} · {item.status}</li>)}</ul></> : <p>None.</p>}
    {!current && <p role="alert">The encounter or draft changed. Review the current submission again.</p>}
    {error && <p role="alert">{error}</p>}
    <div className="work-actions">
      <button className="work-secondary" disabled={busy} onClick={back}>Back to reasoning</button>
      {!current ? <button disabled={busy} onClick={again}>Review again</button> :
        <button disabled={busy} onClick={confirm}>Confirm submission</button>}
    </div>
  </section>;
}

function App() {
  const state = useSyncExternalStore(client.subscribe, client.getSnapshot);
  const [signInResult] = useState(() => new URL(location.href).searchParams.get("signin"));
  const [section, setSection] = useState<Section>(signInResult ? "interview" : location.hash.startsWith("#library-") ? "library" : new URL(location.href).searchParams.has("play") ? "overview" : "library");
  const [review, setReview] = useState<SubmissionReview | null>(null);
  const [reviewError, setReviewError] = useState("");
  const [reviewBusy, setReviewBusy] = useState(false);
  const heading = useRef<HTMLHeadingElement>(null);
  const restoredReview = useRef(false);
  const play = state.projection?.target_id || "";
  const session = useMemo(() => play && state.databaseId ? new DraftSession({
    store: draftStore, key: draftKey(state.databaseId, play), journal,
    writer: crypto.randomUUID(), uuid: () => crypto.randomUUID(),
  }) : null, [play, state.databaseId]);
  const view = useSyncExternalStore(session?.subscribe || noSubscribe, session?.getSnapshot || noDraft);
  useEffect(() => { void client.initialize(new URL(location.href).searchParams.get("play") || ""); }, []);
  useEffect(() => {
    if (!signInResult) return;
    const url = new URL(location.href);
    url.searchParams.delete("signin");
    history.replaceState(history.state, "", url);
  }, [signInResult]);
  useEffect(() => {
    if (!session) return;
    void session.open();
    return () => session.dispose();
  }, [session]);
  useEffect(() => {
    if (!session || view.status !== "error" || !session.hasUnsavedChanges()) return;
    const warn = (event: BeforeUnloadEvent) => { event.preventDefault(); event.returnValue = ""; };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [session, view.status]);
  useEffect(() => {
    setReview(null); setReviewError("");
  }, [play, state.databaseId]);
  useEffect(() => {
    if (restoredReview.current || state.phase !== "ready" ||
        (session && ["loading", "saving"].includes(view.status))) return;
    restoredReview.current = true;
    if (!session || !state.projection || state.pending || state.issue) { forgetReview(journal); return; }
    const recovered = recoverReview(journal, state.databaseId, state.projection, view.draft);
    if (recovered.review && view.status === "ready") {
      setReview(recovered.review); setSection("reasoning");
    } else if (recovered.stale || recovered.review) {
      forgetReview(journal); setSection("reasoning");
      setReviewError("The saved review changed. Review the current submission again.");
    }
  }, [session, view, state]);
  useEffect(() => {
    if (session && state.projection?.status === "encounter_complete" && !state.pending && !state.issue) {
      void session.seal(submittedDraft(state.projection));
      forgetReview(journal);
      setReview(null);
    }
  }, [session, state.projection, state.pending, state.issue]);
  useEffect(() => {
    const refresh = () => { if (document.visibilityState === "visible" && client.canAct()) void client.refresh(); };
    window.addEventListener("focus", refresh);
    document.addEventListener("visibilitychange", refresh);
    return () => { window.removeEventListener("focus", refresh); document.removeEventListener("visibilitychange", refresh); };
  }, []);
  useEffect(() => {
    if (state.phase !== "ready") return;
    const url = new URL(location.href);
    if (play) url.searchParams.set("play", play); else url.searchParams.delete("play");
    history.replaceState(history.state, "", url);
  }, [play, state.phase]);
  function navigate(id: Section) {
    forgetReview(journal); setSection(id); setReview(null); setReviewError("");
    if(id!=="library" && location.hash.startsWith("#library-")){
      const url=new URL(location.href);url.hash="";history.replaceState(history.state,"",url);
    }
    requestAnimationFrame(() => heading.current?.focus());
  }
  async function leaveDraft() {
    if (!session?.hasUnsavedChanges()) return true;
    await session.flush();
    return !session.hasUnsavedChanges() || window.confirm(
      "The draft could not be saved. Copy its fields before leaving. Leave this encounter anyway?");
  }
  async function select(id: string) {
    if (await leaveDraft() && await client.select(id)) navigate("overview");
  }
  async function start(id: string, provider?: string, condition?: string) {
    if (await leaveDraft() && await client.start(id, provider, condition)) navigate("overview");
  }
  async function signIn() {
    if (!await leaveDraft()) return;
    const url = await client.beginSignIn();
    if (url) location.assign(url);
  }
  async function startReview() {
    if (!session || reviewBusy) return;
    setReviewBusy(true); setReviewError("");
    try {
      if (!await client.refresh() || !await session.flush()) throw Error("Save the draft and reconnect before reviewing.");
      const latest = client.getSnapshot();
      if (latest.databaseId !== state.databaseId || latest.projection?.target_id !== play)
        throw Error("The encounter changed. Open the current draft again.");
      const next = makeReview(latest.databaseId, latest.projection!, session.getSnapshot().draft);
      rememberReview(journal, next);
      setReview(next);
    } catch (error) { setReviewError(error instanceof Error ? error.message : "The review could not be prepared."); }
    finally { setReviewBusy(false); }
  }
  async function confirmReview() {
    if (!review || !session || reviewBusy) return;
    setReviewBusy(true); setReviewError("");
    try {
      if (!await client.refresh() || !await session.flush()) throw Error("Save the draft and reconnect before submitting.");
      const latest = client.getSnapshot();
      if (!reviewIsCurrent(review, latest.databaseId, latest.projection, session.getSnapshot().draft)) {
        setReviewError("Nothing was submitted. Review the updated encounter."); return;
      }
      const ok = await client.command("submit_diagnosis", review.payload, review.binding);
      if (ok) { forgetReview(journal); setReview(null); }
      else if (!client.getSnapshot().pending) setReviewError("Submission was not confirmed. Review the current encounter.");
    } catch (error) { setReviewError(error instanceof Error ? error.message : "Submission could not be checked."); }
    finally { setReviewBusy(false); }
  }
  const title = sections.find(s => s.id === section)!.label;
  const projection=state.projection;
  const citationControls=projection?.status==="active"&&projection.data.clinical?{
    cited:view.draft.cited,
    eligible:new Set(projection.data.clinical.evidence.map(item=>item.id)),
    disabled:!session||!client.canAct()||reviewBusy||!["ready","saving"].includes(view.status)||projection.data.continuation_status==="restore_blocked",
    change:(id:string,checked:boolean)=>{
      const latest=client.getSnapshot(),draft=session?.getSnapshot();
      if(!session||!draft||!client.canAct()||reviewBusy||latest.databaseId!==state.databaseId||
        !["ready","saving"].includes(draft.status))return;
      const next=updateReleasedCitation(draft.draft,latest.projection,play,id,checked);
      if(next!==draft.draft)session.edit(next);
    },
  }:null;
  return <ClinicalCitationContext.Provider value={citationControls}><div className="work-shell">
    <Sidebar state={state} section={section} navigate={navigate} />
    <main id="main-content" tabIndex={-1} className="work-main">
      <div className="work-topline"><span>{section === "developer" ? "Local developer workspace" : "Local clinical workspace"}</span><span className="work-badge">{section === "library" ? "Fictional practice" : section === "progress" ? "Learning summary" : section === "developer" ? "Isolated engineering" : encounterKind(state)}</span></div>
      <header className="work-heading"><div><p className="work-eyebrow">{section === "developer" ? "Developer workspace" : "Clinical workspace"}</p>
        <h1 ref={heading} tabIndex={-1}>{title}</h1>
        <p className="work-muted">{section === "developer" ? "Isolated engineering model state" :
          section === "library" ? "Choose an assessment or return to an existing encounter" : section === "progress" ? "Validated fictional practice history" : state.projection?.data.clinical ? `${state.projection.status==="encounter_complete"?"Completed fictional assessment":state.projection.status==="active"?"Active fictional assessment":"Encounter requires attention"} · revision ${state.projection.revision}` : state.projection ? `${state.projection.data.case_id || "Encounter"} · ${state.projection.status} · revision ${state.projection.revision}` : "No encounter selected"}</p>
      </div>{section !== "developer" && section !== "progress" && section !== "library" && state.projection && !recoveryBlocked(state) && <div className="work-clock"><span>Clinical time</span><strong>{state.projection?.data.clinical ? clinicalTime(state.projection.elapsed_ms) : formatTime(state.projection?.elapsed_ms)}</strong></div>}</header>
      {section !== "developer" && <div className="work-notice" role="status" aria-live="polite">{state.message}</div>}
      {state.phase === "ready" && !state.issue && projection?.data.clinical && projection.status === "active" && !recoveryBlocked(state) &&
        ["interview","examinations","investigations","reasoning"].includes(section) &&
        <PatientContext projection={projection} />}
      {["overview","interview","examinations","investigations","reasoning"].includes(section)&&
        !recoveryBlocked(state)&&state.projection?.data.clinical&&trajectoryAtHorizon(state.projection.elapsed_ms)&&
        <p className="work-recovery" role="note" aria-label="Model time boundary">
          Authored six-hour trajectory boundary reached. The modeled state is held at its boundary; later fictional samples may differ from measurement variation without further modeled progression.
        </p>}
      {section !== "developer" && (state.projection?.status === "restore_blocked" ||
        state.projection?.data.continuation_status === "restore_blocked") &&
        <p className="work-recovery" role="alert">This encounter cannot be continued. Check the local runtime
          and database backup, or select another saved encounter.</p>}
      {section !== "developer" && state.projection?.status === "unsupported_model_version" &&
        <p className="work-recovery" role="alert">This encounter uses a retired physiology model and cannot be continued. Select another saved encounter.</p>}
      {state.pending && <button disabled={state.busy} onClick={() => void client.retry()}>Retry same request</button>}
      {state.issue && ["unreadable", "different_database", "restore_blocked"].includes(state.issue) &&
        <button onClick={() => client.discard()}>Discard saved request after checking</button>}
      {(state.phase === "error" || state.issue === "storage_unavailable") &&
        <button onClick={() => location.reload()}>Reload workspace</button>}
      {state.projection && !state.projection.data.clinical && section !== "developer" && section !== "progress" && section !== "library" && !recoveryBlocked(state) && <section className="work-card"><h2>Patient monitor</h2>
        <p className="work-muted">Committed readings are shown when a Pulse-backed encounter is available.
          The PME illustration uses synthetic sinus timing. The native preview uses Pulse model signals.</p>
        <Monitor key={state.projection.target_id} projection={state.projection} />
        <PulseMonitorPreview key={state.projection.target_id} projection={state.projection}
          load={p => client.monitorPreview(p)} />
      </section>}
      {signInResult === "failed" && section === "interview" &&
        <p className="work-recovery" role="alert">Sign-in did not complete. You can try again.</p>}
      {section === "library" && <CaseLibrary state={state} enabled={client.canAct()} select={id=>void select(id)} resume={()=>navigate("overview")} start={(id,provider,condition)=>void start(id,provider,condition)} />}
      {section === "overview" && <Overview projection={state.projection} navigate={navigate} />}
      {section === "data-sources" && <DataSources state={state} />}
      {section === "progress" && <LearningProgress summary={state.clinicalProgress} refresh={() => void client.refresh()} canRefresh={client.canAct()} />}
      {section === "examinations" && state.projection?.data.clinical && <ClinicalExaminations projection={state.projection} client={client} />}
      {section === "interview" && <Interview state={state} signIn={() => void signIn()} />}
      {section === "investigations" && <Investigations state={state} />}
      {section === "investigations" && <PulseTraces state={state} />}
      {section === "investigations" && <PulseLaboratory state={state} />}
      {section === "developer" && <DeveloperSandbox csrf={() => client.csrfToken()} />}
      {session && section !== "developer" && <DraftRecovery session={session} view={view} />}
      {section === "reasoning" && (review && state.projection?.status === "active" ?
        <ReviewScreen review={review} diagnoses={state.projection?.data.clinical?.diagnosis_catalog} current={view.status === "ready" && reviewIsCurrent(review, state.databaseId, state.projection, view.draft)}
          busy={reviewBusy || state.busy || state.pending || !!state.issue} error={reviewError}
          back={() => { forgetReview(journal); setReview(null); setReviewError(""); }} again={() => void startReview()} confirm={() => void confirmReview()} /> :
        <Reasoning state={state} view={view} session={session} busy={reviewBusy}
          error={reviewError} startReview={() => void startReview()} />)}
      <footer className="work-footer"><a href="./workspace-third-party-notices.txt">Third-party notices</a></footer>
    </main>
  </div></ClinicalCitationContext.Provider>;
}
createRoot(document.getElementById("workspace-root")!).render(<App />);
