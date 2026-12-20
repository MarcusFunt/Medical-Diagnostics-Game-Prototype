const KEY = "medical-game.developer.pending.v1";
const KINDS = new Set(["select_model", "set_parameters", "advance", "checkpoint", "restore"]);
const ID = /^[0-9a-f]{32}$/;
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const object = value => value !== null && typeof value === "object" && !Array.isArray(value);

export function parseDeveloperPending(raw) {
  if (typeof raw !== "string" || raw.length > 12000) return null;
  try {
    const r = JSON.parse(raw);
    if (!object(r) || Object.keys(r).length !== 5 || !ID.test(r.database_id) ||
        !UUID.test(r.command_id) || !Number.isSafeInteger(r.expected_revision) || r.expected_revision < 0 ||
        !KINDS.has(r.kind) || !object(r.payload)) return null;
    return r;
  } catch { return null; }
}

// This journal and its server state are independent of clinical drafts and commands.
export class DeveloperClient {
  constructor({ fetcher, csrf, storage, uuid }) {
    this.fetcher = fetcher; this.csrf = csrf; this.storage = storage; this.uuid = uuid;
    this.listeners = new Set(); this.pending = null;
    this.snapshot = { phase: "loading", enabled: false, authorized: false, busy: false,
      state: null, pending: false, unreadable: false, message: "" };
  }
  getSnapshot = () => this.snapshot;
  subscribe = listener => { this.listeners.add(listener); return () => this.listeners.delete(listener); };
  update(patch) { this.snapshot = { ...this.snapshot, ...patch }; for (const fn of this.listeners) fn(); }
  async json(path, body) {
    const response = await this.fetcher("/api/developer/" + path, { cache: "no-store",
      ...(body === undefined ? {} : { method: "POST", headers: {
        "Content-Type": "application/json", "X-Local-Request": this.csrf() }, body: JSON.stringify(body) }) });
    const result = await response.json();
    if (!response.ok && response.status !== 403) throw Error("The developer service is unavailable.");
    return result;
  }
  async run(fn) {
    if (this.snapshot.busy) return false;
    this.update({ busy: true });
    try { return await fn(); }
    catch {
      this.update({ ...(this.snapshot.phase === "loading" ? { phase: "error" } : {}),
        message: this.pending ? "Response uncertain. Retry the saved developer command." :
        "The developer service or local storage is unavailable." });
      return false;
    } finally { this.update({ busy: false }); }
  }
  async loadState() {
    const state = await this.json("state");
    if (state.status === "forbidden") {
      this.update({ authorized: false, state: null, message: "Sign in again to continue." }); return false;
    }
    if (state.status === "developer_database_unrecognized") {
      this.update({ state: null, message: "The configured developer database belongs to another application." }); return false;
    }
    if (state.status === "restore_blocked" && !state.database_id) {
      this.update({ state: null, message: "Developer state is missing. Restore the developer database from backup." }); return false;
    }
    if (!["ok", "restore_blocked"].includes(state.status) || !ID.test(state.database_id) ||
        !Number.isSafeInteger(state.revision) || !Array.isArray(state.rules) ||
        !Array.isArray(state.configurations) || !Array.isArray(state.checkpoints)) throw Error("invalid_state");
    this.update({ state, phase: "ready", authorized: true,
      ...(this.pending && this.pending.database_id !== state.database_id ?
        { message: "The developer database changed. Check it before discarding the saved command." } : {}) });
    return true;
  }
  initialize() {
    return this.run(async () => {
      const raw = this.storage.getItem(KEY);
      this.pending = parseDeveloperPending(raw);
      this.update({ pending: !!this.pending, unreadable: raw !== null && !this.pending });
      const session = await this.json("session");
      this.update({ phase: "ready", enabled: session.enabled === true, authorized: session.authorized === true });
      if (session.authorized === true) await this.loadState();
      return true;
    });
  }
  login(token) {
    return this.run(async () => {
      const result = await this.json("login", { token });
      if (result.status !== "authorized") {
        this.update({ message: result.status === "rate_limited" ? "Too many attempts. Try again later." :
          "Developer authorization was denied." }); return false;
      }
      this.update({ authorized: true, message: "Developer access granted." });
      return this.loadState();
    });
  }
  logout() {
    return this.run(async () => {
      await this.json("logout", {});
      this.update({ authorized: false, state: null, message: "Developer access closed." }); return true;
    });
  }
  refresh() { return this.run(() => this.loadState()); }
  command(kind, payload) {
    return this.run(async () => {
      const state = this.snapshot.state;
      if (!this.snapshot.authorized || !state || this.pending || this.snapshot.unreadable || !KINDS.has(kind)) return false;
      const request = { database_id: state.database_id, expected_revision: state.revision,
        command_id: this.uuid(), kind, payload };
      const raw = JSON.stringify(request);
      if (!parseDeveloperPending(raw)) throw Error("invalid_command");
      this.storage.setItem(KEY, raw);
      this.pending = request; this.update({ pending: true, message: "Sending developer command…" });
      return this.deliver();
    });
  }
  async deliver() {
    if (!this.pending || !this.snapshot.authorized) return false;
    const result = await this.json("command", this.pending);
    if (result.status === "forbidden") {
      this.update({ authorized: false, state: null, message: "Sign in again to retry the saved command." }); return false;
    }
    if (["database_mismatch", "restore_blocked", "storage_failed", "invalid_request", "internal_error"].includes(result.status)) {
      this.update({ message: "The command remains saved. Check the developer database before discarding it." }); return false;
    }
    const definitive = ["committed", "revision_conflict", "idempotency_conflict", "invalid_command",
      "invalid_parameters", "invalid_time", "unsupported_model", "checkpoint_not_found", "capacity_exceeded"];
    if (!definitive.includes(result.status)) throw Error("unconfirmed");
    this.storage.removeItem(KEY); this.pending = null;
    this.update({ pending: false, message: result.status === "committed" ?
      (result.replayed ? "Previously committed command recovered." : "Developer command committed.") :
      "Command rejected · " + result.status + ". The current state was refreshed." });
    await this.loadState();
    return result.status === "committed";
  }
  retry() { return this.run(() => this.deliver()); }
  discard() {
    if (this.snapshot.busy) return;
    try {
      this.storage.removeItem(KEY); this.pending = null;
      this.update({ pending: false, unreadable: false, message: "Saved command discarded." });
    } catch { this.update({ message: "The saved command could not be removed." }); }
  }
}
