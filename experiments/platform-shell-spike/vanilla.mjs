import { initialState, reduce, derive, profiles } from "./model.mjs";
import { attachMonitor } from "./monitor-adapter.mjs";

const root = document.getElementById("app");
let state = initialState(document.body.dataset.mode);
let pme = false, detach = null, timer = null;
const escape = s => String(s).replace(/[&<>"']/g, c => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
})[c]);
const sandbox = state.mode === "sandbox";
const clinicalLink = "./index.html", sandboxLink = "./sandbox.html";
function monitorMarkup() {
  return '<div class="monitor-area" data-monitor-root><div class="monitor-screen" data-monitor-screen></div>' +
    '<dl data-monitor-values></dl><p class="helper" data-monitor-status></p>' +
    '<p data-monitor-measurements></p><p role="status" data-monitor-renderer-status></p></div>';
}
function render() {
  if (detach) { detach(); detach = null; }
  const active = document.activeElement?.id, view = derive(state);
  const title = sandbox ? "Developer sandbox" : state.section === "overview" ? "Patient overview" : "Results";
  const metric = r => '<div class="metric"><div class="metric-label">' + escape(r.label) +
    '</div><div class="metric-value">' + r.value + '</div><div class="metric-unit">' + escape(r.unit) + '</div></div>';
  const nav = '<nav class="nav" aria-label="Workspaces">' +
    (sandbox ? '<a href="' + clinicalLink + '">Clinical preview</a><a href="' + sandboxLink + '" aria-current="page">Developer sandbox</a>' :
      ["overview", "results"].map(s => '<button id="nav-' + s + '" data-section="' + s + '"' +
        (state.section === s ? ' aria-current="page"' : '') + '>' + (s === "overview" ? "Patient overview" : "Results") + '</button>').join("") +
        '<a href="' + sandboxLink + '">Developer sandbox</a>') + '</nav>';
  const profile = '<label class="profile-field">Engineering profile<select id="profile">' + profiles.map(p =>
    '<option value="' + escape(p.id) + '"' + (p.id === state.profileId ? ' selected' : '') + '>' + escape(p.label) + '</option>').join("") + '</select></label>';
  let content = "";
  if (sandbox) {
    content = '<section class="card"><div class="card-head"><div><h2>Preview controls</h2>' +
      '<p class="helper">Local fixture controls. Changes remain in this tab.</p></div></div>' +
      '<div class="controls"><button id="run" data-action="' + (state.running ? "pause" : "run") + '">' +
      (state.running ? "Pause" : "Run") + '</button><button id="step" class="secondary" data-action="step">Step 1 s</button>' +
      '<button id="reset" class="secondary" data-action="reset">Reset preview</button></div>' +
      '<div class="parameter-grid">' + view.rows.map(r => '<form class="parameter" data-param="' + escape(r.code) + '">' +
        '<label for="param-' + escape(r.code) + '">' + escape(r.label) + ' · ' + escape(r.unit) + '</label>' +
        '<div class="form-line"><input id="param-' + escape(r.code) + '" name="value" type="number" step="any" min="' + r.min +
        '" max="' + r.max + '" value="' + r.value + '" required' + (r.mutable ? '' : ' disabled') + '>' +
        '<button class="secondary" type="submit">Apply</button></div><p class="helper">Range ' + r.min + ' to ' + r.max +
        '</p></form>').join("") + '</div><p class="notice" role="status">' + escape(state.notice) + '</p></section>';
  } else if (state.section === "overview") {
    content = '<section aria-label="Fixture vital signs"><h2>Fixture values</h2><div class="metrics">' +
      view.rows.map(metric).join("") + '</div></section><section class="card"><div class="card-head"><div>' +
      '<h2>Bedside monitor</h2><p class="helper">Illustrative display driven by fixed fixture targets.</p></div>' +
      '<button id="toggle-monitor" class="secondary" data-action="monitor" aria-expanded="' + state.monitor + '">' + (state.monitor ? "Hide monitor" : "Show monitor") +
      '</button></div><div class="trace" role="img" aria-label="Illustrative fixed trace, not diagnostic ECG"' +
      (view.projection && !state.monitor ? '' : ' hidden') + '>' +
      '<div class="trace-label">Fixed illustration · engineering fixture</div>' +
      '<svg viewBox="0 0 600 90" aria-hidden="true"><polyline points="0,56 35,56 47,51 57,56 75,56 82,70 90,10 98,75 108,56 130,56 145,49 160,56 185,56 195,51 205,56 223,56 230,70 238,10 246,75 256,56 278,56 293,49 308,56 333,56 343,51 353,56 371,56 378,70 386,10 394,75 404,56 426,56 441,49 456,56 481,56 491,51 501,56 519,56 526,70 534,10 542,75 552,56 575,56 590,49 600,56"/></svg></div>' +
      (state.monitor ? (pme && view.projection ? monitorMarkup() :
        '<p class="notice" role="status">PME or the required targets are unavailable for this preview.</p>') : '') + '</section>';
  } else {
    content = '<section class="card"><div class="card-head"><div><h2>Fixture results</h2>' +
      '<p class="helper">Fixed engineering values with their declared units.</p></div></div>' +
      '<div class="table-wrap"><table><thead><tr><th>Measurement</th><th>Value</th><th>Unit</th><th>Source</th></tr></thead><tbody>' +
      view.rows.map(r => '<tr><td>' + escape(r.label) + '</td><td>' + r.value + '</td><td>' + escape(r.unit) +
        '</td><td>Fixture</td></tr>').join("") + '</tbody></table></div></section>';
  }
  root.innerHTML = '<div class="shell"><aside class="sidebar"><div class="brand"><span class="mark" aria-hidden="true">+</span>' +
    '<div><strong>Simulation platform</strong><small>Workspace preview</small></div></div><p class="caption">Workspaces</p>' +
    nav + '<section class="patient-context" aria-label="Engineering patient identity"><p class="caption">Engineering patient</p>' +
    '<strong>' + escape(view.identity.id) + '</strong><small>' + view.identity.age + ' years · ' +
    escape(view.identity.sex) + ' · profile ' + escape(view.identity.version) + '</small></section>' +
    '<p class="sidebar-note">Engineering preview<br>Fixed data · no clinical use</p></aside>' +
    '<main class="main" id="main-content" tabindex="-1"><div class="content"><div class="topline">' +
    '<span>Local workspace</span><span class="badge">Engineering fixture</span></div><div class="heading">' +
    '<div><p class="eyebrow">' + (sandbox ? "Developer workspace" : "Clinical workspace") + '</p><h1>' + title + '</h1>' +
    '<p class="muted">Preview time ' + view.clock + ' · revision ' + state.revision + '</p></div>' + profile +
    '</div>' + content + '</div></main></div>';
  if (active) document.getElementById(active)?.focus();
  const host = root.querySelector("[data-monitor-root]");
  if (host) detach = attachMonitor(host, view.projection);
  if (state.running && timer === null) timer = setInterval(() => dispatch({ type: "tick" }), 1000);
  if (!state.running && timer !== null) { clearInterval(timer); timer = null; }
}
function dispatch(action) { state = reduce(state, action); render(); }
root.addEventListener("click", e => {
  const el = e.target.closest("button");
  if (!el) return;
  if (el.dataset.section) dispatch({ type: "section", value: el.dataset.section });
  if (el.dataset.action) dispatch({ type: el.dataset.action === "step" ? "advance" : el.dataset.action, value: 1000 });
});
root.addEventListener("change", e => {
  if (e.target.id === "profile") dispatch({ type: "profile", value: e.target.value });
});
root.addEventListener("submit", e => {
  const form = e.target.closest("[data-param]");
  if (!form) return;
  e.preventDefault();
  dispatch({ type: "parameter", code: form.dataset.param, value: Number(new FormData(form).get("value")) });
});
render();
fetch("/spike-capabilities").then(r => r.json()).then(data => { pme = data.pme === true; if (state.monitor) render(); }).catch(() => {});
window.addEventListener("pagehide", () => { if (detach) detach(); if (timer !== null) clearInterval(timer); });
