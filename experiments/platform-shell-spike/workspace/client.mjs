import { PENDING_KEY, encodePending, parsePending, isUncertainResponse } from "../../playable-slice/pending-request.mjs";
import { resolveSessionSelection } from "../../playable-slice/ui-model.mjs";
import { decodeWaveform } from "./waveform.mjs";
import { decodeVolume } from "./volume.mjs";
import { decodeCine } from "./cine.mjs";
import { assertWorkspaceProjection } from "./clinical-projection.mjs";
import { parseClinicalProgress } from "./learning-progress.mjs";

const databaseIdPattern = /^[0-9a-f]{32}$/;
const interviewKey = (databaseId, play) => "medical-game.interview-draft.v1:" + databaseId + ":" + play;
const authState = state => ({ connected: state.auth?.connected === true,
  model: state.auth?.connected === true && typeof state.auth.model === "string" ? state.auth.model : null,
  ...(state.auth?.provider && state.auth.provider !== "siwc" ? { provider: state.auth.provider } : {}) });
function interviewFailure(cause) {
  if (cause === "luna_auth_required")
    return "Sign in again to continue the interview. Your question was kept.";
  if (String(cause).startsWith("luna_refresh_blocked_"))
    return "The interview connection could not be refreshed. Disconnect and sign in again. Your question was kept.";
  if (["response_not_grounded", "unsupported_assertion", "invalid_model_output"].includes(cause))
    return "The patient response could not be verified. Your question was kept for retry.";
  if (cause === "invalid_command")
    return "The question was not accepted. Check it and try again.";
  if (cause === "revision_conflict" || cause === "stale_revision")
    return "The encounter changed. Check the current history and try again.";
  return "The patient response is unavailable. Your question was kept for retry.";
}
const initial = () => ({
  phase: "loading", busy: false, databaseId: "", catalog: [], clinicalCases: [], generationRoutes: [], clinicalProgress: null, sessions: [],
  projection: null, artifact: null, platformCatalog: [], pulseConditions: [], referenceSources: [], pending: false, issue: null,
  auth: { connected: false, model: null }, interviewQuestion: "", interviewIssue: null,
  interviewDraftError: false, message: "Loading local workspace…",
});

// Clinical state comes from the server projection. This client owns only
// request recovery, navigation data and the currently open artifact.
export class WorkspaceClient {
  constructor({ fetcher, storage, uuid }) {
    this.fetcher = fetcher;
    this.storage = storage;
    this.uuid = uuid;
    this.snapshot = initial();
    this.listeners = new Set();
    this.request = null;
    this.started = false;
  }
  getSnapshot = () => this.snapshot;
  subscribe = listener => {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  };
  update(patch) {
    this.snapshot = { ...this.snapshot, ...patch };
    for (const listener of this.listeners) listener();
  }
  async json(path, body) {
    const response = await this.fetcher(path, {
      cache: "no-store",
      ...(body === undefined ? {} : {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Local-Request": this.csrf },
        body: JSON.stringify(body),
      }),
    });
    if (!response.ok) throw Error("The local server did not respond successfully.");
    return response.json();
  }
  async bootstrap(play = "") {
    const state = await this.json("/api/bootstrap?view=workspace" + (play ? "&play=" + encodeURIComponent(play) : ""));
    if (state.status !== "ok" || !databaseIdPattern.test(state.database_id || "") ||
        typeof state.csrf !== "string" || !Array.isArray(state.sessions) ||
        !Array.isArray(state.catalog?.data?.playable_case_ids)) throw Error("The local workspace is unavailable.");
    assertWorkspaceProjection(state);
    return state;
  }
  acceptBootstrap(state, play) {
    this.csrf = state.csrf;
    const selection = resolveSessionSelection(state, play);
    const scope = selection.playId ? interviewKey(state.database_id, selection.playId) : null;
    let interview = {};
    if (scope !== this.interviewScope) {
      this.interviewScope = scope;
      try {
        const saved = scope ? this.storage.getItem(scope) : null;
        interview = { interviewQuestion: typeof saved === "string" && saved.length <= 2000 ? saved : "",
          interviewIssue: null, interviewDraftError: false };
      } catch {
        interview = { interviewQuestion: "", interviewIssue: null, interviewDraftError: true };
      }
    }
    this.update({
      ...interview, auth: authState(state),
      phase: "ready", databaseId: state.database_id,
      catalog: state.catalog.data.playable_case_ids, sessions: state.sessions,
      clinicalCases: Array.isArray(state.catalog.data.clinical_cases) ? state.catalog.data.clinical_cases : [],
          generationRoutes: state.clinical_generation_routes ?? [],
          clinicalProgress: parseClinicalProgress(state.clinical_progress),
      platformCatalog: Array.isArray(state.platform_catalog) ? state.platform_catalog : [],
      pulseConditions: Array.isArray(state.pulse_conditions) ? state.pulse_conditions : [],
      referenceSources: Array.isArray(state.reference_sources) ? state.reference_sources.filter(source =>
        source && typeof source.url === "string" && source.url.startsWith("https://")) : [],
      projection: selection.projection, artifact: null,
      message: selection.missing ? "That saved encounter was not found." :
        selection.projection?.status === "unsupported_model_version" ? "This encounter uses a retired physiology model and cannot be continued." :
        selection.playId ? "Encounter restored." : "Choose a fictional encounter.",
    });
  }
  async initialize(requested = "") {
    if (this.started) return;
    this.started = true;
    let raw;
    try { raw = this.storage.getItem(PENDING_KEY); }
    catch {
      this.update({ phase: "blocked", issue: "storage_unavailable",
        message: "Session storage is unavailable. Changes are blocked." });
      return;
    }
    const recovered = parsePending(raw);
    const play = recovered?.path === "/api/action" ? recovered.body.playthrough_id : requested;
    try {
      const state = await this.bootstrap(play);
      this.acceptBootstrap(state, play);
      if (raw !== null && !recovered) {
        this.update({ issue: "unreadable", message: "A saved request could not be read. Check the encounter before discarding it." });
      } else if (recovered && recovered.databaseId !== state.database_id) {
        this.update({ issue: "different_database", message: "The saved request belongs to a different database." });
      } else if (recovered) {
        this.request = recovered;
        this.update({ pending: true, message: "An earlier request needs to be retried." });
      }
    } catch (error) {
      this.update({ phase: "error", message: error.message || "Cannot load the local workspace." });
    }
  }
  canAct() {
    const s = this.snapshot;
    return s.phase === "ready" && !s.busy && !s.pending && !s.issue;
  }
  csrfToken() { return this.csrf || ""; }
  async run(operation) {
    if (this.snapshot.busy) return false;
    this.update({ busy: true });
    try { return await operation(); }
    catch (error) {
      this.update({ message: this.request ?
        "Response uncertain. Retry the same request before making another change." :
        error.message || "The operation failed." });
      return false;
    } finally { this.update({ busy: false }); }
  }
  async select(play) {
    if (!this.canAct()) return false;
    return this.run(async () => {
      const state = await this.bootstrap(play);
      this.acceptBootstrap(state, play);
      return true;
    });
  }
  async begin(path, body) {
    let raw;
    try {
      raw = encodePending(this.snapshot.databaseId, path, body);
      this.storage.setItem(PENDING_KEY, raw);
    } catch {
      this.update({ issue: "storage_unavailable", message: "The request could not be saved. No change was sent." });
      return false;
    }
    this.request = parsePending(raw);
    this.update({ pending: true, message: "Sending request…" });
    return this.deliver();
  }
  async deliver() {
    const request = this.request;
    if (!request) return false;
    const result = await this.json(request.path, request.body);
    if (result.status === "database_mismatch") {
      this.request = null;
      this.update({ pending: false, issue: "different_database", message: "The local database changed. Check the encounter before discarding the request." });
      return false;
    }
    if (result.status === "unsupported_model_version" || result.receipt?.status === "unsupported_model_version") {
      this.update({ issue: "restore_blocked", pending: true,
        message: "This encounter uses a retired model. Check the saved encounter before discarding the request." });
      return false;
    }
    if (isUncertainResponse(result)) {
      if ((result.receipt?.status || result.status) === "restore_blocked") {
        const blockedProjection = result.projection?.target_id === request.body.playthrough_id &&
          result.projection.status === "restore_blocked" ? result.projection : this.snapshot.projection;
        this.update({ issue: "restore_blocked", pending: true, projection: blockedProjection,
          message: "Restoration is blocked. This request may already have committed. Check the encounter and backup before discarding it." });
        return false;
      }
      throw Error("The server did not confirm the request.");
    }
    const starting = request.path === "/api/start";
    const definitive = ["not_found", "unsupported_command", "invalid_command", "case_not_found", "unsupported_operation"];
    const status = starting ? result.status : result.receipt?.status ??
      (definitive.includes(result.status) ? result.status : undefined);
    if (typeof status !== "string" || ["internal_error", "invalid_request", "storage_failed"].includes(status)) {
      throw Error("The server did not confirm the request.");
    }
    const play = starting ? (status === "committed" ? result.playthrough_id : this.snapshot.projection?.target_id || "") :
      request.body.playthrough_id;
    if (typeof play !== "string") throw Error("The server did not identify the encounter.");
    const state = await this.bootstrap(play);
    if (state.database_id !== request.databaseId) {
      this.request = null;
      this.update({ pending: false, issue: "different_database", message: "The local database changed. Check the encounter before discarding the request." });
      return false;
    }
    // A receipt alone is not enough to clear the recovery journal if the
    // authoritative refreshed encounter is missing, blocked or older.
    if (status === "committed") {
      const confirmed=state.projection;
      if (confirmed?.target_id === play && (["restore_blocked", "unsupported_model_version"].includes(confirmed.status) ||
          ["restore_blocked", "unsupported_model_version"].includes(confirmed.data?.continuation_status))) {
        this.update({issue:"restore_blocked",pending:true,projection:confirmed,
          message:"Continuation is blocked. This request may already have committed. Check the encounter before discarding it."});
        return false;
      }
      const receiptRevision=starting ? result.projection?.revision : result.receipt?.revision;
      if (!confirmed || confirmed.target_id!==play || !["active","encounter_complete"].includes(confirmed.status) ||
          (!starting && result.receipt?.target_id !== undefined && result.receipt.target_id !== play) ||
          (receiptRevision!=null && (!Number.isSafeInteger(receiptRevision) || receiptRevision<0 ||
                                     confirmed.revision<receiptRevision)))
        throw Error("The committed encounter could not be reconciled.");
    }
    this.storage.removeItem(PENDING_KEY);
    this.request = null;
    if (!starting && request.body.kind === "ask_patient" && status === "committed")
      this.clearCommittedInterview(request);
    this.acceptBootstrap(state, play);
    const interviewIssue = !starting && request.body.kind === "ask_patient" && status !== "committed"
      ? interviewFailure(result.receipt?.data?.cause || status) : null;
    this.update({ pending: false, issue: null,
      ...(!starting && request.body.kind === "ask_patient" ? { interviewIssue } : {}),
      message: status === "committed" ? "Change saved." : status === "not_modeled"
        ? "This option is not modeled in this fictional encounter; no result was recorded." : status === "cancellation_closed"
        ? "Collection has begun or the order is no longer cancellable. No change was made." : "No change: " + status + "." });
    return status === "committed";
  }
  async start(caseId, providerConfiguration, pulseCondition) {
    const generated=this.snapshot.generationRoutes.some(route=>route.id===caseId);
    if (!this.canAct() || !(this.snapshot.catalog.includes(caseId) || generated)) return false;
    if (generated && (providerConfiguration || pulseCondition)) return false;
    if (pulseCondition && (providerConfiguration || !this.snapshot.pulseConditions.some(c => c.id === pulseCondition))) return false;
    return this.run(() => this.begin("/api/start", { case_id: caseId, command_id: this.uuid(),
      ...(providerConfiguration ? { provider_configuration: providerConfiguration } : {}),
      ...(pulseCondition ? { pulse_condition: pulseCondition } : {}) }));
  }
  // Refresh only the read model. An unresolved mutation must be reconciled first.
  async refresh() {
    if (!this.canAct()) return false;
    const play = this.snapshot.projection?.target_id || "";
    return this.run(async () => {
      const state = await this.bootstrap(play);
      const selection = resolveSessionSelection(state, play);
      const old = this.snapshot.projection, next = selection.projection;
      if (state.database_id !== this.snapshot.databaseId || old?.target_id !== next?.target_id ||
          old?.revision !== next?.revision || old?.status !== next?.status) this.acceptBootstrap(state, play);
      else {
        this.csrf = state.csrf;
        this.update({ auth: authState(state), sessions: state.sessions, catalog: state.catalog.data.playable_case_ids,
          clinicalCases: Array.isArray(state.catalog.data.clinical_cases) ? state.catalog.data.clinical_cases : [],
          generationRoutes: state.clinical_generation_routes ?? [],
          clinicalProgress: parseClinicalProgress(state.clinical_progress),
          platformCatalog: Array.isArray(state.platform_catalog) ? state.platform_catalog : [],
          pulseConditions: Array.isArray(state.pulse_conditions) ? state.pulse_conditions : [],
          referenceSources: Array.isArray(state.reference_sources) ? state.reference_sources.filter(source =>
            source && typeof source.url === "string" && source.url.startsWith("https://")) : [] });
      }
      return true;
    });
  }
  setInterviewQuestion(value) {
    const p = this.snapshot.projection;
    if (!this.canAct() || !p || typeof value !== "string" || value.length > (p.data.clinical ? 2000 : 500)) return false;
    const key = interviewKey(this.snapshot.databaseId, p.target_id);
    try {
      if (value) this.storage.setItem(key, value);
      else this.storage.removeItem(key);
      this.update({ interviewQuestion: value, interviewIssue: null, interviewDraftError: false });
      return true;
    } catch {
      this.update({ interviewQuestion: value, interviewDraftError: true });
      return false;
    }
  }
  clearCommittedInterview(request) {
    const key = interviewKey(request.databaseId, request.body.playthrough_id);
    try {
      const saved = this.storage.getItem(key);
      if (saved !== null && saved.trim() === request.body.payload?.question) this.storage.removeItem(key);
      if (key === this.interviewScope && this.snapshot.interviewQuestion.trim() === request.body.payload?.question)
        this.update({ interviewQuestion: "", interviewDraftError: false, interviewIssue: null });
    } catch {
      this.update({ interviewDraftError: true });
    }
  }
  async askPatient(useModel = false) {
    const s = this.snapshot, p = s.projection;
    const question = s.interviewQuestion.trim();
    if (!this.canAct() || !p || p.status !== "active" || p.data?.continuation_status === "restore_blocked" ||
        ((useModel || !p.data.clinical) && !s.auth.connected) || s.interviewDraftError || !question ||
        question.length > (p.data.clinical ? 2000 : 500)) return false;
    return this.command("ask_patient", { question, ...(p.data.clinical && useModel ? { use_model: true } : {}) });
  }
  async beginSignIn() {
    if (!this.canAct()) return false;
    return this.run(async () => {
      const play = this.snapshot.projection?.target_id;
      const returnTo = play && /^demo-[0-9a-f]{32}$/.test(play) ? "/workspace/?play=" + play : "/workspace/";
      const response = await this.json("/api/auth/start", { return_to: returnTo });
      let url;
      try { url = new URL(response.url); } catch { throw Error("Sign-in is unavailable."); }
      if (url.origin !== "https://auth.openai.com" || url.pathname !== "/api/accounts/authorize" ||
          url.username || url.password) throw Error("Sign-in is unavailable.");
      return url.href;
    });
  }
  async signOut() {
    if (!this.canAct()) return false;
    return this.run(async () => {
      try { await this.json("/api/auth/logout", {}); }
      catch (error) {
        try {
          const state = await this.bootstrap(this.snapshot.projection?.target_id || "");
          this.update({ auth: authState(state) });
        } catch { /* The next refresh will check the connection. */ }
        throw error;
      }
      this.update({ auth: { connected: false, model: null }, message: "Patient interview disconnected." });
      return true;
    });
  }
  async command(kind, payload, reviewed) {
    const projection = this.snapshot.projection;
    if (!this.canAct() || !projection || ["restore_blocked", "unsupported_model_version"].includes(projection.status) ||
        ["restore_blocked", "unsupported_model_version"].includes(projection.data?.continuation_status)) return false;
    if (kind === "submit_diagnosis" && (projection.status !== "active" || !reviewed ||
        reviewed.databaseId !== this.snapshot.databaseId ||
        reviewed.playthroughId !== projection.target_id || reviewed.revision !== projection.revision)) {
      this.update({ message: "The encounter changed. Review the current submission again." });
      return false;
    }
    return this.run(() => this.commandWithinRun(kind, payload, reviewed));
  }
  async commandWithinRun(kind, payload, reviewed) {
    const p = this.snapshot.projection;
    if (!p) return false;
    return this.begin("/api/action", { playthrough_id: p.target_id,
      command_id: this.uuid(), kind, payload,
      expected_revision: reviewed ? reviewed.revision : p.revision });
  }
  async inspect(item) {
    if (!this.canAct() || !this.snapshot.projection?.data?.released_results?.[item]) return false;
    return this.run(async () => {
      const p = this.snapshot.projection;
      if (p.status === "active" && p.data?.continuation_status !== "restore_blocked" &&
          !await this.commandWithinRun("open_artifact", { item_id: item })) return false;
      const body = { playthrough_id: p.target_id, item_id: item };
      const asset = await this.json("/api/asset", body);
      if (asset.status !== "available") throw Error("The released result is unavailable.");
      const alternative = await this.json("/api/asset", { ...body, text: true });
      this.update({ artifact: { item, data: asset.artifact || {}, text: alternative.artifact?.text || "Text alternative unavailable." },
        message: "Result opened." });
      return true;
    });
  }
  closeArtifact() { this.update({ artifact: null }); }
  async monitorPreview(projection) {
    const response = await this.json("/api/monitor-preview", {
      playthrough_id: projection.target_id, revision: projection.revision,
    });
    if (response.status !== "available" || response.revision !== projection.revision ||
        response.manifest?.sampling?.start_ms !== Math.floor(projection.elapsed_ms / 20) * 20 ||
        response.manifest?.sampling?.sample_rate_hz !== 50 ||
        response.manifest?.shape?.join(",") !== "200,4" ||
        response.manifest?.channels?.map(c => c.code).join(",") !== "arterial-pressure,lead-iii,heart-rate,heart-rhythm")
      throw Error("The native preview is unavailable or stale.");
    return decodeWaveform(response);
  }
  async inspectWaveform(artifactId) {
    const projection = this.snapshot.projection;
    const clinical = projection?.data?.clinical?.evidence?.some(item =>
      item.kind === "investigation" && item.body?.artifact?.artifact_id === artifactId);
    const released = projection?.data?.platform?.artifacts?.some(item => item.artifact_id === artifactId) ||
      projection?.data?.pulse_investigations?.orders?.some(order =>
        order.status === "released" && order.artifact?.artifact_id === artifactId) || clinical;
    if (!this.canAct() || !released) return false;
    return this.run(async () => {
      if (!clinical && projection.status === "active" &&
          !await this.commandWithinRun("open_platform_artifact", { artifact_id: artifactId })) return false;
      const response = await this.json("/api/waveform", { playthrough_id: projection.target_id, artifact_id: artifactId });
      if (response.status !== "available" || response.manifest?.artifact_id !== artifactId)
        throw Error("The released waveform is unavailable.");
      const waveform = await decodeWaveform(response);
      this.update({ artifact: { item: artifactId, data: {}, text: "", waveform }, message: "Released waveform opened." });
      return true;
    });
  }
  async inspectVolume(artifactId) {
    const projection = this.snapshot.projection;
    const released = projection?.data?.platform?.artifacts?.some(
      item => item.artifact_id === artifactId && item.format === "u16le-volume");
    if (!this.canAct() || !released) return false;
    return this.run(async () => {
      if (projection.status === "active" &&
          !await this.commandWithinRun("open_platform_artifact", { artifact_id: artifactId })) return false;
      const response = await this.json("/api/volume", { playthrough_id: projection.target_id, artifact_id: artifactId });
      if (response.status !== "available" || response.manifest?.artifact_id !== artifactId)
        throw Error("The released image stack is unavailable.");
      const volume = await decodeVolume(response);
      this.update({ artifact: { item: artifactId, data: {}, text: "", volume }, message: "Released image stack opened." });
      return true;
    });
  }
  async inspectCine(artifactId) {
    const projection = this.snapshot.projection;
    const released = projection?.data?.platform?.artifacts?.some(
      item => item.artifact_id === artifactId && item.format === "u16le-cine");
    if (!this.canAct() || !released) return false;
    return this.run(async () => {
      if (projection.status === "active" &&
          !await this.commandWithinRun("open_platform_artifact", { artifact_id: artifactId })) return false;
      const response = await this.json("/api/cine", { playthrough_id: projection.target_id, artifact_id: artifactId });
      if (response.status !== "available" || response.manifest?.artifact_id !== artifactId)
        throw Error("The released cine is unavailable.");
      const cine = await decodeCine(response);
      this.update({ artifact: { item: artifactId, data: {}, text: "", cine }, message: "Released cine opened." });
      return true;
    });
  }
  async retry() {
    if (!this.request || this.snapshot.busy || (this.snapshot.issue && this.snapshot.issue !== "restore_blocked")) return false;
    return this.run(() => this.deliver());
  }
  discard() {
    if (this.snapshot.busy || !["unreadable", "different_database", "restore_blocked"].includes(this.snapshot.issue)) return;
    try {
      this.storage.removeItem(PENDING_KEY);
      this.request = null;
      this.update({ issue: null, pending: false, message: "Saved request discarded. Check the encounter before continuing." });
    } catch {
      this.update({ issue: "storage_unavailable", message: "The saved request could not be removed." });
    }
  }
}
