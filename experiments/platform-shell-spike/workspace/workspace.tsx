import React, { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { createRoot } from "react-dom/client";
import { createMonitorPanel } from "../../playable-slice/monitor.mjs";
import { renderDebriefHtml } from "../../playable-slice/ui-model.mjs";
import { WorkspaceClient } from "./client.mjs";
import type { Projection, Snapshot } from "./client.mjs";
import { formatTime, investigations, previewPoints } from "./view-model.mjs";
import { WaveformViewer } from "./waveform-viewer";

type Section = "overview" | "investigations" | "reasoning";
const sections: { id: Section; label: string }[] = [
  { id: "overview", label: "Encounter" },
  { id: "investigations", label: "Investigations" },
  { id: "reasoning", label: "Reasoning" },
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

function Sidebar({ state, section, navigate, select }: {
  state: Snapshot; section: Section; navigate: (id: Section) => void; select: (id: string) => void;
}) {
  const enabled = client.canAct();
  return <aside className="work-sidebar">
    <div className="work-brand"><span className="work-mark" aria-hidden="true">+</span>
      <div><strong>Medical Diagnostics</strong><small>Clinical workspace</small></div></div>
    <nav aria-label="Workspace sections" className="work-nav">
      {sections.map(s => <button key={s.id} aria-current={section === s.id ? "page" : undefined}
        disabled={state.busy || (s.id !== "overview" && !state.projection)} onClick={() => navigate(s.id)}>{s.label}</button>)}
    </nav>
    <div className="work-side-group"><h2>Case library</h2>
      {state.catalog.map(id => <button key={id} disabled={!enabled}
        onClick={() => { void client.start(id).then(ok => { if (ok) navigate("overview"); }); }}>
        New play · {id}</button>)}
      {state.platformCatalog.length > 0 && state.catalog.includes("Fixture-A") &&
        <button disabled={!enabled} onClick={() => {
          void client.start("Fixture-A", "waveform-1").then(ok => { if (ok) navigate("overview"); });
        }}>New provider encounter · Fixture-A</button>}
    </div>
    <div className="work-side-group"><h2>Saved encounters</h2>
      {state.sessions.length ? state.sessions.map((session, index) =>
        <button key={session.playthrough_id} disabled={!enabled}
          aria-current={state.projection?.target_id === session.playthrough_id ? "true" : undefined}
          aria-label={`Open encounter ${index + 1}, ${session.case_id}, ${session.status}, ${formatTime(session.elapsed_ms)}`}
          onClick={() => select(session.playthrough_id)}>
          <strong>{session.case_id}</strong><small>{session.status} · {formatTime(session.elapsed_ms)}</small>
        </button>) : <p>No saved encounters.</p>}
    </div>
    <a className="work-legacy-link" href="/">Open existing player</a>
  </aside>;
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
  if (!projection) return <section className="work-card">
    <h2>Choose an encounter</h2>
    <p>Start a fictional software fixture from the case library or open a saved encounter.</p>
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

function Investigations({ state }: { state: Snapshot }) {
  const p = state.projection;
  if (!p) return null;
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

function PlatformInvestigations({ state }: { state: Snapshot }) {
  const p = state.projection!, platform = p.data.platform!;
  const disabled = !client.canAct() || p.status !== "active";
  return <>
    <section className="work-card"><h2>Provider investigations</h2>
      <p className="work-muted">Fictional engineering data. Results appear after collection, processing and release.</p>
      <ul className="work-list">{state.platformCatalog.map(definition =>
        <li key={definition.investigation_id + ":" + definition.version}>
          <div><strong>{definition.label}</strong><small>{definition.investigation_id} · v{definition.version}</small></div>
          <button disabled={disabled} onClick={() => void client.command("order_platform_investigation", {
            order_id: "order-" + crypto.randomUUID(), investigation_id: definition.investigation_id, version: definition.version,
          })}>Order {definition.investigation_id}</button>
        </li>)}</ul>
      <div className="work-actions" aria-label="Advance clinical time">
        <button className="work-secondary" disabled={disabled} onClick={() => void client.command("wait", { duration_ms: 1000 })}>Advance 1 s</button>
        <button className="work-secondary" disabled={disabled} onClick={() => void client.command("wait", { duration_ms: 5000 })}>Advance 5 s</button>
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
            onClick={() => void client.inspectWaveform(id)}>Inspect {order.investigation_id}</button>)}</div>
        </li>)}</ul> : <p>No provider investigations ordered.</p>}
    </section>
    {state.artifact?.waveform && <section className="work-card" aria-label="Released result">
      <div className="work-card-heading"><h2>Released waveform</h2>
        <button className="work-secondary" onClick={() => client.closeArtifact()}>Close result</button></div>
      <WaveformViewer key={state.artifact.item} waveform={state.artifact.waveform} />
    </section>}
  </>;
}

type Draft = { leading: string; alternative: string; reasoning: string };
const emptyDraft = (): Draft => ({ leading: "", alternative: "", reasoning: "" });
function Reasoning({ state, draft, setDraft, cited, setCited }: {
  state: Snapshot; draft: Draft; setDraft: (draft: Draft) => void;
  cited: string[]; setCited: (ids: string[]) => void;
}) {
  const p = state.projection;
  if (!p) return null;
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
  const disabled = !client.canAct() || p.status !== "active" || p.data.continuation_status === "restore_blocked";
  return <section className="work-card"><h2>Submit a diagnosis</h2>
    <p className="work-muted">The current fixture uses fictional labels only.</p>
    <form className="work-form" onSubmit={event => {
      event.preventDefault();
      void client.command("submit_diagnosis", { leading_diagnosis: draft.leading,
        differential: draft.alternative && draft.alternative !== draft.leading ?
          [draft.leading, draft.alternative] : [draft.leading], reasoning: draft.reasoning,
        ...(p.data.platform ? { evidence_ids: cited } : {}) });
    }}>
      <fieldset disabled={disabled}>
        {p.data.platform && <fieldset className="work-evidence"><legend>Released waveform evidence</legend>
          {p.data.platform.orders.flatMap(order => (order.artifact_ids || []).map((id, index) =>
            <label key={id}><input type="checkbox" checked={cited.includes(id)} onChange={event =>
              setCited(event.target.checked ? [...cited, id] : cited.filter(value => value !== id))} />
              Cite {order.investigation_id}{index ? ` (${index + 1})` : ""} · {order.order_id.slice(-8)}
            </label>))}
          {!p.data.platform.artifacts.length && <p>No waveform has been released.</p>}
        </fieldset>}
        <label>Leading diagnosis<select required value={draft.leading}
          onChange={event => setDraft({ ...draft, leading: event.target.value })}>
          <option value="">Select a label</option><option>DX-A</option><option>DX-B</option>
        </select></label>
        <label>Alternative diagnosis<select value={draft.alternative}
          onChange={event => setDraft({ ...draft, alternative: event.target.value })}>
          <option value="">None</option><option>DX-A</option><option>DX-B</option>
        </select></label>
        <label>Reasoning<textarea rows={4} maxLength={1200} value={draft.reasoning}
          onChange={event => setDraft({ ...draft, reasoning: event.target.value })} /></label>
        <button type="submit">Submit diagnosis</button>
      </fieldset>
    </form>
  </section>;
}

function App() {
  const state = useSyncExternalStore(client.subscribe, client.getSnapshot);
  const [section, setSection] = useState<Section>("overview");
  const [draft, setDraft] = useState<Draft>(emptyDraft);
  const [cited, updateCited] = useState<string[]>([]);
  const heading = useRef<HTMLHeadingElement>(null);
  const play = state.projection?.target_id || "";
  const evidenceKey = play && state.databaseId ? `medical-game.evidence-draft.v1:${state.databaseId}:${play}` : "";
  useEffect(() => { void client.initialize(new URL(location.href).searchParams.get("play") || ""); }, []);
  useEffect(() => { setDraft(emptyDraft()); }, [play]);
  useEffect(() => {
    let ids: string[] = [];
    try {
      const saved = evidenceKey ? JSON.parse(sessionStorage.getItem(evidenceKey) || "[]") : [];
      if (Array.isArray(saved) && saved.every(id => typeof id === "string")) ids = saved;
    } catch { /* Draft storage is optional. */ }
    updateCited(ids);
  }, [evidenceKey]);
  useEffect(() => {
    if (evidenceKey && state.projection?.status === "encounter_complete") {
      try { sessionStorage.removeItem(evidenceKey); } catch { /* Draft storage is optional. */ }
      updateCited([]);
    }
  }, [evidenceKey, state.projection?.status]);
  function setCited(ids: string[]) {
    updateCited(ids);
    if (evidenceKey) try { sessionStorage.setItem(evidenceKey, JSON.stringify(ids)); } catch { /* Draft storage is optional. */ }
  }
  useEffect(() => {
    if (state.phase !== "ready") return;
    const url = new URL(location.href);
    if (play) url.searchParams.set("play", play); else url.searchParams.delete("play");
    history.replaceState(history.state, "", url);
  }, [play, state.phase]);
  function navigate(id: Section) {
    setSection(id);
    requestAnimationFrame(() => heading.current?.focus());
  }
  function select(id: string) {
    void client.select(id).then(ok => { if (ok) navigate("overview"); });
  }
  const title = sections.find(s => s.id === section)!.label;
  return <div className="work-shell">
    <Sidebar state={state} section={section} navigate={navigate} select={select} />
    <main id="main-content" tabIndex={-1} className="work-main">
      <div className="work-topline"><span>Local clinical workspace</span><span className="work-badge">Engineering fixture</span></div>
      <header className="work-heading"><div><p className="work-eyebrow">Clinical workspace</p>
        <h1 ref={heading} tabIndex={-1}>{title}</h1>
        <p className="work-muted">{state.projection ? `${state.projection.data.case_id || "Encounter"} · ${state.projection.status} · revision ${state.projection.revision}` : "No encounter selected"}</p>
      </div><div className="work-clock"><span>Clinical time</span><strong>{formatTime(state.projection?.elapsed_ms)}</strong></div></header>
      <div className="work-notice" role="status" aria-live="polite">{state.message}</div>
      {(state.projection?.status === "restore_blocked" ||
        state.projection?.data.continuation_status === "restore_blocked") &&
        <p className="work-recovery" role="alert">This encounter cannot be continued. Check the local runtime
          and database backup, or select another saved encounter.</p>}
      {state.pending && <button disabled={state.busy} onClick={() => void client.retry()}>Retry same request</button>}
      {state.issue && ["unreadable", "different_database", "restore_blocked"].includes(state.issue) &&
        <button onClick={() => client.discard()}>Discard saved request after checking</button>}
      {(state.phase === "error" || state.issue === "storage_unavailable") &&
        <button onClick={() => location.reload()}>Reload workspace</button>}
      {state.projection && <section className="work-card"><h2>Patient monitor</h2>
        <p className="work-muted">Committed readings are shown when a Pulse-backed encounter is available.
          The optional monitor illustration is synthetic.</p>
        <Monitor key={state.projection.target_id} projection={state.projection} />
      </section>}
      {section === "overview" && <Overview projection={state.projection} navigate={navigate} />}
      {section === "investigations" && <Investigations state={state} />}
      {section === "reasoning" && <Reasoning state={state} draft={draft} setDraft={setDraft} cited={cited} setCited={setCited} />}
      <footer className="work-footer"><a href="./workspace-third-party-notices.txt">Third-party notices</a></footer>
    </main>
  </div>;
}
createRoot(document.getElementById("workspace-root")!).render(<App />);
