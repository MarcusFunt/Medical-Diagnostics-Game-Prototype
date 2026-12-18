import React, { useEffect, useMemo, useReducer, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { initialState, reduce, derive, profiles } from "./model.mjs";
import type { Action, Identity, Mode, Row, State } from "./model.mjs";
import { attachMonitor } from "./monitor-adapter.mjs";

const mode = document.body.dataset.mode as Mode;
const trace = "0,56 35,56 47,51 57,56 75,56 82,70 90,10 98,75 108,56 130,56 145,49 160,56 185,56 195,51 205,56 223,56 230,70 238,10 246,75 256,56 278,56 293,49 308,56 333,56 343,51 353,56 371,56 378,70 386,10 394,75 404,56 426,56 441,49 456,56 481,56 491,51 501,56 519,56 526,70 534,10 542,75 552,56 575,56 590,49 600,56";

function Navigation({ state, dispatch, identity }: { state: State; dispatch: React.Dispatch<Action>; identity: Identity }) {
  const sandbox = state.mode === "sandbox";
  return <aside className="sidebar">
    <div className="brand"><span className="mark" aria-hidden="true">+</span>
      <div><strong>Simulation platform</strong><small>Workspace preview</small></div></div>
    <p className="caption">Workspaces</p>
    <nav className="nav" aria-label="Workspaces">
      {sandbox ? <><a href="./react.html">Clinical preview</a>
        <a href="./react-sandbox.html" aria-current="page">Developer sandbox</a></> :
        <>{(["overview", "results"] as const).map(s =>
          <button key={s} id={"nav-" + s} aria-current={state.section === s ? "page" : undefined}
            onClick={() => dispatch({ type: "section", value: s })}>
            {s === "overview" ? "Patient overview" : "Results"}</button>)}
          <a href="./react-sandbox.html">Developer sandbox</a></>}
    </nav>
    <section className="patient-context" aria-label="Engineering patient identity">
      <p className="caption">Engineering patient</p><strong>{identity.id}</strong>
      <small>{identity.age} years · {identity.sex} · profile {identity.version}</small>
    </section>
    <p className="sidebar-note">Engineering preview<br />Fixed data · no clinical use</p>
  </aside>;
}
function Metrics({ rows }: { rows: Row[] }) {
  return <section aria-label="Fixture vital signs"><h2>Fixture values</h2>
    <div className="metrics">{rows.map(r => <div className="metric" key={r.code}>
      <div className="metric-label">{r.label}</div><div className="metric-value">{r.value}</div>
      <div className="metric-unit">{r.unit}</div></div>)}</div></section>;
}
function Monitor({ projection, available }: { projection: unknown; available: boolean }) {
  const root = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!root.current || !available || !projection) return;
    return attachMonitor(root.current, projection);
  }, [projection, available]);
  return <div ref={root} className="monitor-area" data-monitor-root="">
    <div className="monitor-screen" data-monitor-screen="" />
    <dl data-monitor-values="" /><p className="helper" data-monitor-status="" />
    <p data-monitor-measurements="" /><p role="status" data-monitor-renderer-status="" />
  </div>;
}
function Overview({ state, rows, projection, pme, dispatch }: {
  state: State; rows: Row[]; projection: unknown; pme: boolean; dispatch: React.Dispatch<Action>
}) {
  return <><Metrics rows={rows} /><section className="card">
    <div className="card-head"><div><h2>Bedside monitor</h2>
      <p className="helper">Illustrative display driven by fixed fixture targets.</p></div>
      <button id="toggle-monitor" className="secondary" aria-expanded={state.monitor}
        onClick={() => dispatch({ type: "monitor" })}>
        {state.monitor ? "Hide monitor" : "Show monitor"}</button></div>
    <div className="trace" role="img" aria-label="Illustrative fixed trace, not diagnostic ECG" hidden={!projection || state.monitor}>
      <div className="trace-label">Fixed illustration · engineering fixture</div>
      <svg viewBox="0 0 600 90" aria-hidden="true"><polyline points={trace} /></svg>
    </div>
    {state.monitor && (pme && projection ? <Monitor projection={projection} available={pme} /> :
      <p className="notice" role="status">PME or the required targets are unavailable for this preview.</p>)}
  </section></>;
}
function Results({ rows }: { rows: Row[] }) {
  return <section className="card"><div className="card-head"><div><h2>Fixture results</h2>
    <p className="helper">Fixed engineering values with their declared units.</p></div></div>
    <div className="table-wrap"><table><thead><tr><th>Measurement</th><th>Value</th><th>Unit</th><th>Source</th></tr></thead>
      <tbody>{rows.map(r => <tr key={r.code}><td>{r.label}</td><td>{r.value}</td><td>{r.unit}</td><td>Fixture</td></tr>)}</tbody>
    </table></div></section>;
}
function Sandbox({ state, rows, dispatch }: { state: State; rows: Row[]; dispatch: React.Dispatch<Action> }) {
  function apply(event: React.FormEvent<HTMLFormElement>, code: string) {
    event.preventDefault();
    const value = Number(new FormData(event.currentTarget).get("value"));
    dispatch({ type: "parameter", code, value });
  }
  return <section className="card"><div className="card-head"><div><h2>Preview controls</h2>
    <p className="helper">Local fixture controls. Changes remain in this tab.</p></div></div>
    <div className="controls">
      <button id="run" onClick={() => dispatch({ type: state.running ? "pause" : "run" })}>{state.running ? "Pause" : "Run"}</button>
      <button id="step" className="secondary" onClick={() => dispatch({ type: "advance", value: 1000 })}>Step 1 s</button>
      <button id="reset" className="secondary" onClick={() => dispatch({ type: "reset" })}>Reset preview</button>
    </div>
    <div className="parameter-grid">{rows.map(r =>
      <form className="parameter" key={r.code + "-" + r.value} onSubmit={e => apply(e, r.code)}>
        <label htmlFor={"param-" + r.code}>{r.label} · {r.unit}</label>
        <div className="form-line"><input id={"param-" + r.code} name="value" type="number" step="any"
          min={r.min} max={r.max} defaultValue={r.value} required disabled={!r.mutable} />
          <button className="secondary" type="submit">Apply</button></div>
        <p className="helper">Range {r.min} to {r.max}</p>
      </form>)}</div><p className="notice" role="status">{state.notice}</p>
  </section>;
}
function App() {
  const [state, dispatch] = useReducer(reduce, mode, initialState);
  const [pme, setPme] = useState(false);
  const view = useMemo(() => derive(state), [state]);
  useEffect(() => {
    let active = true;
    fetch("/spike-capabilities").then(r => r.json()).then(data => { if (active) setPme(data.pme === true); }).catch(() => {});
    return () => { active = false; };
  }, []);
  useEffect(() => {
    if (!state.running) return;
    const timer = setInterval(() => dispatch({ type: "tick" }), 1000);
    return () => clearInterval(timer);
  }, [state.running]);
  const sandbox = state.mode === "sandbox";
  const title = sandbox ? "Developer sandbox" : state.section === "overview" ? "Patient overview" : "Results";
  return <div className="shell"><Navigation state={state} dispatch={dispatch} identity={view.identity} />
    <main className="main" id="main-content" tabIndex={-1}><div className="content">
      <div className="topline"><span>Local workspace</span><span className="badge">Engineering fixture</span></div>
      <div className="heading"><div><p className="eyebrow">{sandbox ? "Developer workspace" : "Clinical workspace"}</p>
        <h1>{title}</h1><p className="muted">Preview time {view.clock} · revision {state.revision}</p></div>
        <label className="profile-field">Engineering profile<select id="profile" value={state.profileId}
          onChange={e => dispatch({ type: "profile", value: e.target.value })}>
          {profiles.map(p => <option key={p.id} value={p.id}>{p.label}</option>)}</select></label>
      </div>
      {sandbox ? <Sandbox state={state} rows={view.rows} dispatch={dispatch} /> : state.section === "overview"
        ? <Overview state={state} rows={view.rows} projection={view.projection} pme={pme} dispatch={dispatch} />
        : <Results rows={view.rows} />}
    </div></main></div>;
}
createRoot(document.getElementById("app")!).render(<App />);
