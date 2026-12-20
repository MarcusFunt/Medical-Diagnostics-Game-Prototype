import { PENDING_KEY, encodePending, parsePending, isUncertainResponse } from "../../playable-slice/pending-request.mjs";
import { resolveSessionSelection } from "../../playable-slice/ui-model.mjs";
import { decodeWaveform } from "./waveform.mjs";

const databaseIdPattern = /^[0-9a-f]{32}$/;
const initial = () => ({
  phase: "loading", busy: false, databaseId: "", catalog: [], sessions: [],
  projection: null, artifact: null, platformCatalog: [], pending: false, issue: null, message: "Loading local workspace…",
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
    return state;
  }
  acceptBootstrap(state, play) {
    this.csrf = state.csrf;
    const selection = resolveSessionSelection(state, play);
    this.update({
      phase: "ready", databaseId: state.database_id,
      catalog: state.catalog.data.playable_case_ids, sessions: state.sessions,
      platformCatalog: Array.isArray(state.platform_catalog) ? state.platform_catalog : [],
      projection: selection.projection, artifact: null,
      message: selection.missing ? "That saved encounter was not found." :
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
    this.storage.removeItem(PENDING_KEY);
    this.request = null;
    this.acceptBootstrap(state, play);
    this.update({ pending: false, issue: null, message: status === "committed" ? "Change saved." : "No change: " + status + "." });
    return status === "committed";
  }
  async start(caseId, providerConfiguration) {
    if (!this.canAct() || !this.snapshot.catalog.includes(caseId)) return false;
    return this.run(() => this.begin("/api/start", { case_id: caseId, command_id: this.uuid(),
      ...(providerConfiguration ? { provider_configuration: providerConfiguration } : {}) }));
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
        this.update({ sessions: state.sessions, catalog: state.catalog.data.playable_case_ids,
          platformCatalog: Array.isArray(state.platform_catalog) ? state.platform_catalog : [] });
      }
      return true;
    });
  }
  async command(kind, payload, reviewed) {
    const projection = this.snapshot.projection;
    if (!this.canAct() || !projection || projection.status === "restore_blocked" ||
        projection.data?.continuation_status === "restore_blocked") return false;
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
  async inspectWaveform(artifactId) {
    const projection = this.snapshot.projection;
    const released = projection?.data?.platform?.artifacts?.some(item => item.artifact_id === artifactId);
    if (!this.canAct() || !released) return false;
    return this.run(async () => {
      if (projection.status === "active" &&
          !await this.commandWithinRun("open_platform_artifact", { artifact_id: artifactId })) return false;
      const response = await this.json("/api/waveform", { playthrough_id: projection.target_id, artifact_id: artifactId });
      if (response.status !== "available" || response.manifest?.artifact_id !== artifactId)
        throw Error("The released waveform is unavailable.");
      const waveform = await decodeWaveform(response);
      this.update({ artifact: { item: artifactId, data: {}, text: "", waveform }, message: "Released waveform opened." });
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
