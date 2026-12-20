import React, { useEffect, useState, useSyncExternalStore } from "react";
import { DeveloperClient } from "./developer-client.mjs";
import type { DeveloperState } from "./developer-client.mjs";

const labels: Record<string, string> = {
  heart_rate: "Heart rate", systolic_pressure: "Systolic pressure",
  diastolic_pressure: "Diastolic pressure", respiratory_rate: "Respiratory rate",
};

function exportState(state: DeveloperState) {
  const blob = new Blob([JSON.stringify(state, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url; a.download = "developer-sandbox-r" + state.revision + ".json"; a.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function DeveloperSandbox({ csrf }: { csrf: () => string }) {
  const [service] = useState(() => new DeveloperClient({
    fetcher: window.fetch.bind(window), csrf, storage: window.sessionStorage, uuid: () => crypto.randomUUID(),
  }));
  const view = useSyncExternalStore(service.subscribe, service.getSnapshot);
  const [running, setRunning] = useState(false);
  const [token, setToken] = useState("");
  useEffect(() => { void service.initialize(); }, [service]);
  const state = view.state;
  const blocked = view.busy || view.pending || view.unreadable;
  useEffect(() => {
    if (!running || blocked || !state || state.status !== "ok") return;
    if (state.time_ms === null || state.time_ms + 1000 > state.max_time_ms) { setRunning(false); return; }
    const timer = window.setTimeout(() => {
      void service.command("advance", { duration_ms: 1000 }).then(ok => { if (!ok) setRunning(false); });
    }, 1000);
    return () => window.clearTimeout(timer);
  }, [running, blocked, state, service]);
  if (!view.authorized) return <section className="work-card">
    <h2>Developer access</h2>
    <p>{view.phase === "loading" ? "Checking developer access…" : view.enabled ?
      "Enter the local developer token configured for this server." :
      "Developer access is disabled. Configure the local server token to enable it."}</p>
    {view.enabled && <form className="work-form" onSubmit={event => {
      event.preventDefault(); const value = token; setToken(""); void service.login(value);
    }}><fieldset disabled={view.busy}>
      <label>Developer token<input type="password" autoComplete="off" required maxLength={256}
        value={token} onChange={event => setToken(event.target.value)} /></label>
      <button type="submit">Authorize developer access</button>
    </fieldset></form>}
    <p role="status">{view.message}</p>
    {view.phase !== "loading" && !view.enabled &&
      <button className="work-secondary" disabled={view.busy} onClick={() => void service.initialize()}>Check access</button>}
  </section>;
  return <>
    <section className="work-card">
      <div className="work-card-heading"><h2>Developer model controls</h2>
        <button className="work-secondary" disabled={view.busy} onClick={() => { setRunning(false); void service.logout(); }}>Close developer access</button>
      </div>
      <p className="work-muted">Constant engineering fixtures. Changes stay in the separate developer store.</p>
      <p role="status">{view.message}</p>
      {(view.pending || view.unreadable) && <div className="work-recovery" role="alert">
        <p>{view.unreadable ? "A saved developer command could not be read." : "A developer command needs recovery."}</p>
        <div className="work-actions">
          {view.pending && <button disabled={view.busy} onClick={() => void service.retry()}>Retry same developer command</button>}
          <button className="work-secondary" disabled={view.busy} onClick={() => {
            if (window.confirm("Discard the saved developer command after checking its outcome?")) service.discard();
          }}>Discard saved command</button>
        </div>
      </div>}
      {!state && <button disabled={view.busy} onClick={() => void service.refresh()}>Reload developer state</button>}
      {state && <>
        <p>Revision {state.revision} · {state.time_ms === null ? "Time unavailable" : (state.time_ms / 1000).toFixed(3) + " s"}</p>
        {state.status !== "ok" && <p className="work-recovery" role="alert">
          Current developer state is blocked. Restore a verified checkpoint below.</p>}
        {state.status === "ok" && <>
          <form className="work-form" key={state.revision} onSubmit={event => {
            event.preventDefault(); const fields = new FormData(event.currentTarget);
            const parameters = Object.fromEntries(state.rules.map(rule =>
              [rule.code, { unit: rule.unit, value: Number(fields.get(rule.code)) }]));
            void service.command("set_parameters", { parameters });
          }}><fieldset disabled={blocked || running}>
            <label>Model configuration<select value={state.configuration_id || ""} onChange={event =>
              void service.command("select_model", { configuration_id: event.target.value })}>
              {state.configurations.map(id => <option key={id}>{id}</option>)}
            </select></label>
            {state.rules.map(rule => <label key={rule.code}>{labels[rule.code] || rule.code} · {rule.unit}
              <input name={rule.code} type="number" step="any" min={rule.min} max={rule.max} required
                readOnly={!rule.mutable} defaultValue={state.parameters[rule.code]?.value} />
              <small>Supported range {rule.min}–{rule.max}</small></label>)}
            <button type="submit">Apply parameters</button>
          </fieldset></form>
          <div className="work-actions">
            <button className="work-secondary" disabled={blocked} onClick={() => setRunning(v => !v)}>{running ? "Pause" : "Run"}</button>
            <button className="work-secondary" disabled={blocked || running || (state.time_ms || 0) + 1000 > state.max_time_ms}
              onClick={() => void service.command("advance", { duration_ms: 1000 })}>Advance 1 s</button>
            <button className="work-secondary" disabled={blocked || running} onClick={() => exportState(state)}>Export state</button>
          </div>
        </>}
        <form className="work-form" onSubmit={event => {
          event.preventDefault(); const label = String(new FormData(event.currentTarget).get("label") || "");
          void service.command("checkpoint", { label });
        }}><fieldset disabled={blocked || running || state.status !== "ok"}>
          <label>Checkpoint label<input name="label" required maxLength={80} /></label>
          <button type="submit">Create checkpoint</button>
        </fieldset></form>
      </>}
    </section>
    {state && <section className="work-card"><h2>Checkpoints</h2>
      {state.checkpoints.length ? <ul className="work-list">{state.checkpoints.map(point =>
        <li key={point.id}><div><strong>{point.label}</strong>
          <small>{point.status === "available" ? "Revision " + point.revision + " · " + (point.time_ms! / 1000).toFixed(3) + " s" : "Checkpoint blocked"}</small>
          {point.parameters && <details><summary>Compare parameters</summary><ul>
            {Object.entries(point.parameters).map(([code, value]) => <li key={code}>
              {labels[code] || code} · saved {value.value} {value.unit} · current {state.parameters[code]?.value ?? "unavailable"}
            </li>)}
          </ul></details>}
        </div><button className="work-secondary" disabled={blocked || running || point.status !== "available"}
          onClick={() => void service.command("restore", { id: point.id })}>Restore</button></li>)}</ul> : <p>No checkpoints saved.</p>}
      <button className="work-secondary" disabled={view.busy || running} onClick={() => void service.refresh()}>Refresh developer state</button>
    </section>}
    {state && <section className="work-card"><h2>Developer command log</h2>
      {state.log.length ? <ol>{state.log.map(item => <li key={item.command_id}>{item.kind} · revision {item.revision}</li>)}</ol> :
        <p>No committed commands.</p>}
    </section>}
  </>;
}
