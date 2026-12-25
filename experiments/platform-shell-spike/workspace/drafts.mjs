// Browser-local drafts are presentation state. The encounter authority remains
// responsible for committed submissions. IndexedDB serializes the revision
// comparison and write across tabs, including preservation of conflicting edits.
const dbPattern = /^[a-f0-9]{32}$/;
const idPattern = /^[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}$/;
// A draft is local presentation state, not the authority's diagnosis
// catalog. Preserve future bounded IDs here; makeReview and the server
// verify membership against the actual versioned encounter before submission.
const diagnosisId = value => typeof value === "string" &&
  (value === "" || value === "DX-A" || value === "DX-B" || (value.trim() === value && /^[a-z][a-z0-9_]{0,63}$/.test(value)));
const clone = value => structuredClone(value);
const isRevision = n => Number.isSafeInteger(n) && n >= 0;
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

export function draftKey(databaseId, playthroughId) {
  if (!dbPattern.test(databaseId) || typeof playthroughId !== "string" || !idPattern.test(playthroughId))
    throw Error("Invalid draft identity.");
  return JSON.stringify([databaseId, playthroughId]);
}
export const emptyDraft = () => ({ leading: "", alternative: "", reasoning: "", cited: [] });
function validDraft(d) {
  return d && diagnosisId(d.leading) && diagnosisId(d.alternative) &&
    (d.concurrent === undefined || diagnosisId(d.concurrent)) &&
    (d.concurrent2 === undefined || diagnosisId(d.concurrent2)) &&
    typeof d.reasoning === "string" && d.reasoning.length <= 1200 &&
    Array.isArray(d.cited) && d.cited.length <= 64 &&
    d.cited.every(id => typeof id === "string" && idPattern.test(id)) &&
    new Set(d.cited).size === d.cited.length;
}
function checkedDraft(d) {
  if (!validDraft(d)) throw Error("The saved draft is unreadable.");
  return { leading: d.leading, alternative: d.alternative, reasoning: d.reasoning, cited: [...d.cited],
    ...(d.concurrent !== undefined ? { concurrent: d.concurrent } : {}),
    ...(d.concurrent2 !== undefined ? { concurrent2: d.concurrent2 } : {}) };
}
// The committed payload omits empty optional diagnosis slots. They have
// exactly the same meaning as explicit empty inputs in the local draft.
// Only this representation difference is ignored when sealing; preserve
// any actual diagnosis, reasoning or citation changes as conflicts.
export function sameSubmittedDraft(a, b) {
  const x = checkedDraft(a), y = checkedDraft(b);
  return x.leading === y.leading && x.alternative === y.alternative &&
    (x.concurrent ?? "") === (y.concurrent ?? "") &&
    (x.concurrent2 ?? "") === (y.concurrent2 ?? "") &&
    x.reasoning === y.reasoning && same(x.cited, y.cited);
}
function checkedRecord(r) {
  if (!r) return null;
  if (r.schema !== 1 || !isRevision(r.revision) || r.revision === 0 ||
      !["draft", "submitted"].includes(r.status) || typeof r.writer !== "string")
    throw Error("The saved draft is unreadable.");
  return { ...r, draft: checkedDraft(r.draft) };
}
function checkedConflict(c, key) {
  if (!c || c.key !== key || typeof c.id !== "string" || typeof c.writer !== "string" ||
      !isRevision(c.baseRevision)) throw Error("The conflicting draft is unreadable.");
  return { ...c, draft: checkedDraft(c.draft) };
}
const journalKey = key => "medical-game.draft-journal.v1:" + key;

export class IndexedDraftStore {
  constructor() {
    this.connection = null;
    this.listeners = new Set();
    this.channel = null;
    try { if (typeof BroadcastChannel === "function") this.channel = new BroadcastChannel("medical-game.drafts.v1"); }
    catch { /* Storage events and focus provide a fallback. */ }
    if (this.channel) this.channel.onmessage = event => this.emit(event.data?.key ?? null);
    this.onStorage = event => {
      if (event.key === "medical-game.drafts.signal.v1") this.emit(null);
    };
    this.onFocus = () => this.emit(null);
    if (typeof window !== "undefined") {
      window.addEventListener("storage", this.onStorage);
      window.addEventListener("focus", this.onFocus);
    }
  }
  subscribe(fn) { this.listeners.add(fn); return () => this.listeners.delete(fn); }
  emit(key) { for (const fn of this.listeners) fn(key); }
  changed(key) {
    this.emit(key);
    try { if (this.channel) { this.channel.postMessage({ key }); return; } } catch { /* Fall back to storage. */ }
    if (typeof window !== "undefined") {
      try { window.localStorage.setItem("medical-game.drafts.signal.v1", crypto.randomUUID()); } catch { /* Focus refresh remains available. */ }
    }
  }
  async database() {
    if (!this.connection) {
      this.connection = new Promise((resolve, reject) => {
        if (typeof indexedDB === "undefined") { reject(Error("Draft storage is unavailable.")); return; }
        const request = indexedDB.open("medical-game-workspace-drafts", 1);
        let blocked = false;
        request.onupgradeneeded = () => {
          const db = request.result;
          db.createObjectStore("drafts");
          db.createObjectStore("conflicts", { keyPath: "id" }).createIndex("key", "key");
        };
        request.onblocked = () => { blocked = true; reject(Error("Draft storage is blocked by another tab.")); };
        request.onerror = () => reject(request.error || Error("Draft storage is unavailable."));
        request.onsuccess = () => {
          const db = request.result;
          if (blocked) { db.close(); return; }
          db.onversionchange = () => { db.close(); this.connection = null; };
          resolve(db);
        };
      }).catch(error => { this.connection = null; throw error; });
    }
    return this.connection;
  }
  async transaction(mode, action) {
    const db = await this.database();
    return new Promise((resolve, reject) => {
      const tx = db.transaction(["drafts", "conflicts"], mode);
      let result, failure;
      const abort = error => { failure = error; try { tx.abort(); } catch { /* Already aborted. */ } };
      const handle = (request, fn) => {
        request.onsuccess = () => { try { fn(request.result); } catch (error) { abort(error); } };
      };
      tx.oncomplete = () => resolve(result);
      tx.onabort = () => reject(failure || tx.error || Error("Draft transaction was interrupted."));
      tx.onerror = () => { failure ||= tx.error; };
      try { action(tx.objectStore("drafts"), tx.objectStore("conflicts"), handle, value => { result = value; }); }
      catch (error) { abort(error); }
    });
  }
  async read(key) {
    return this.transaction("readonly", (drafts, conflicts, handle, done) => {
      const data = { record: null, conflicts: [] };
      done(data);
      handle(drafts.get(key), value => { data.record = checkedRecord(value); });
      handle(conflicts.index("key").getAll(key), values => {
        data.conflicts = values.map(value => checkedConflict(value, key)).sort((a, b) => a.id.localeCompare(b.id));
      });
    });
  }
  async save(key, revision, draft, writer, id) {
    const value = checkedDraft(draft);
    if (!isRevision(revision) || typeof writer !== "string" || typeof id !== "string") throw Error("Invalid draft revision.");
    const saved = await this.transaction("readwrite", (drafts, conflicts, handle, done) => {
      handle(drafts.get(key), raw => {
        const current = checkedRecord(raw);
        if ((current?.revision ?? 0) !== revision || current?.status === "submitted") {
          conflicts.put({ id, key, baseRevision: revision, draft: value, writer });
          done(false);
        } else {
          drafts.put({ schema: 1, revision: revision + 1, status: "draft", draft: value, writer }, key);
          done(true);
        }
      });
    });
    this.changed(key);
    return saved;
  }
  async resolve(key, id, revision, keep, writer) {
    const resolved = await this.transaction("readwrite", (drafts, conflicts, handle, done) => {
      handle(conflicts.get(id), raw => {
        if (!raw || raw.key !== key) { done(false); return; }
        const conflict = checkedConflict(raw, key);
        handle(drafts.get(key), value => {
          const current = checkedRecord(value);
          if (keep && ((current?.revision ?? 0) !== revision || current?.status === "submitted")) {
            done(false); return;
          }
          if (keep) drafts.put({ schema: 1, revision: revision + 1, status: "draft",
            draft: conflict.draft, writer }, key);
          conflicts.delete(id);
          done(true);
        });
      });
    });
    if (resolved) this.changed(key);
    return resolved;
  }
  async seal(key, writer, submitted, conflictId) {
    const changed = await this.transaction("readwrite", (drafts, conflicts, handle, done) => {
      handle(drafts.get(key), raw => {
        const current = checkedRecord(raw);
        if (current?.status === "submitted") { done(false); return; }
        const finalDraft = submitted ? checkedDraft(submitted) : current?.draft ?? emptyDraft();
        if (current && !sameSubmittedDraft(current.draft, finalDraft))
          conflicts.put({ id: conflictId, key, baseRevision: current.revision, draft: current.draft, writer: current.writer });
        drafts.put({ schema: 1, revision: (current?.revision ?? 0) + 1, status: "submitted",
          draft: finalDraft, writer }, key);
        done(true);
      });
    });
    if (changed) this.changed(key);
  }
  // An explicit recovery action for an unreadable local record.
  async reset(key, writer) {
    await this.transaction("readwrite", (drafts, conflicts, handle, done) => {
      handle(drafts.get(key), raw => {
        const revision = isRevision(raw?.revision) && raw.revision < Number.MAX_SAFE_INTEGER ? raw.revision : 0;
        drafts.put({ schema: 1, revision: revision + 1, status: "draft", draft: emptyDraft(), writer }, key);
      });
      handle(conflicts.index("key").getAllKeys(key), ids => { for (const id of ids) conflicts.delete(id); });
      done(true);
    });
    this.changed(key);
  }
}

export class DraftSession {
  constructor({ store, key, journal, writer, uuid }) {
    this.store = store; this.key = key; this.journal = journal; this.writer = writer; this.uuid = uuid;
    this.listeners = new Set(); this.revision = 0; this.sequence = 0; this.dirty = false;
    this.task = null; this.opening = null; this.conflictId = null; this.disposed = false;
    this.initialized = false; this.readTicket = 0;
    this.snapshot = { status: "loading", draft: emptyDraft(), revision: 0, conflicts: [], submitted: false, error: "" };
  }
  getSnapshot = () => this.snapshot;
  hasUnsavedChanges = () => this.dirty;
  subscribe = fn => { this.listeners.add(fn); return () => this.listeners.delete(fn); };
  update(patch) {
    this.snapshot = { ...this.snapshot, ...patch };
    if (!this.disposed) for (const fn of this.listeners) fn();
  }
  writeJournal() {
    try {
      this.journal?.setItem(journalKey(this.key), JSON.stringify({ schema: 1, writer: this.writer,
        revision: this.revision, draft: this.snapshot.draft, conflictId: this.conflictId }));
    } catch { /* IndexedDB is still attempted. */ }
  }
  clearJournal() { try { this.journal?.removeItem(journalKey(this.key)); } catch { /* Storage may be unavailable. */ } }
  open() {
    if (!this.opening) {
      this.unsubscribe = this.store.subscribe(key => { if (key === null || key === this.key) void this.refresh(); });
      this.opening = this.initialize();
    }
    return this.opening;
  }
  async initialize() {
    try {
      const data = await this.store.read(this.key);
      this.apply(data);
      let raw = null;
      try { raw = this.journal?.getItem(journalKey(this.key)) ?? null; } catch { /* IndexedDB remains available. */ }
      if (raw !== null) {
        const saved = JSON.parse(raw);
        if (saved.schema !== 1 || typeof saved.writer !== "string" || !isRevision(saved.revision) ||
            !(saved.conflictId === null || typeof saved.conflictId === "string"))
          throw Error("The recovery copy is unreadable.");
        const draft = checkedDraft(saved.draft), current = data.record;
        if (current?.writer === saved.writer && same(current.draft, draft)) {
          this.clearJournal();
        } else {
          this.revision = current?.writer === saved.writer ? current.revision : saved.revision;
          this.conflictId = saved.conflictId || this.uuid();
          this.dirty = true; this.sequence++;
          this.update({ draft, revision: this.revision, status: "saving", error: "" });
          this.writeJournal(); this.startSave();
        }
      }
      this.initialized = true;
      // Catch changes committed between the first read and subscription.
      if (!this.task) await this.refresh();
    } catch (error) { this.update({ status: "error", error: error.message || "Draft storage is unavailable." }); }
  }
  apply({ record, conflicts }) {
    this.revision = record?.revision ?? 0;
    this.update({ draft: record ? clone(record.draft) : emptyDraft(), revision: this.revision,
      conflicts: clone(conflicts), submitted: record?.status === "submitted", error: "",
      status: conflicts.length ? "conflict" : record?.status === "submitted" ? "submitted" : "ready" });
  }
  async refresh() {
    if (!this.initialized || this.task || this.dirty) return;
    const sequence = this.sequence, ticket = ++this.readTicket;
    try {
      const data = await this.store.read(this.key);
      if (!this.task && !this.dirty && sequence === this.sequence && ticket === this.readTicket &&
          (data.record?.revision ?? 0) >= this.revision) this.apply(data);
    } catch (error) {
      if (!this.dirty && ticket === this.readTicket)
        this.update({ status: "error", error: error.message || "Draft storage is unavailable." });
    }
  }
  edit(draft) {
    if (!["ready", "saving"].includes(this.snapshot.status) || this.snapshot.submitted) return false;
    const value = checkedDraft(draft);
    if (same(value, this.snapshot.draft)) return true;
    this.sequence++; this.dirty = true;
    this.conflictId ||= this.uuid();
    this.update({ draft: value, status: "saving", error: "" });
    this.writeJournal();
    this.startSave();
    return true;
  }
  startSave() {
    if (this.task) return;
    this.task = this.saveLoop().finally(() => { this.task = null; });
  }
  async saveLoop() {
    try {
      for (;;) {
       while (this.dirty) {
        const sequence = this.sequence, draft = clone(this.snapshot.draft), id = this.conflictId;
        const saved = await this.store.save(this.key, this.revision, draft, this.writer, id);
        if (!saved) {
          // Stop accepting edits before preserving the final local copy.
          this.update({ status: "conflict" });
          if (sequence !== this.sequence)
            await this.store.save(this.key, this.revision, this.snapshot.draft, this.writer, id);
          this.dirty = false; this.conflictId = null; this.clearJournal();
          this.apply(await this.store.read(this.key));
          return;
        }
        this.revision++;
        if (sequence === this.sequence) {
          this.dirty = false; this.conflictId = null; this.clearJournal();
        } else {
          this.writeJournal();
        }
       }
       const sequence = this.sequence;
       const data = await this.store.read(this.key);
       if (this.dirty || sequence !== this.sequence) continue;
       this.apply(data);
       return;
      }
    } catch (error) {
      this.update({ status: "error", error: error.message || "Draft storage is unavailable." });
    }
  }
  async flush() {
    if (this.opening) await this.opening;
    while (this.task) await this.task;
    return !this.dirty && this.snapshot.status === "ready";
  }
  async retry() {
    if (this.task) await this.task;
    if (!this.initialized) await this.initialize();
    else if (this.dirty) {
      this.update({ status: "saving", error: "" });
      this.startSave(); await this.task;
    } else await this.refresh();
    return this.snapshot.status !== "error";
  }
  async resolve(id, keep) {
    if (this.snapshot.status !== "conflict" || (keep && this.snapshot.submitted)) return false;
    const revision = this.revision;
    try {
      const result = await this.store.resolve(this.key, id, revision, keep, this.writer);
      await this.refresh();
      if (!result) this.update({ error: "The saved draft changed. Review the choices again." });
      return result;
    } catch (error) { this.update({ status: "error", error: error.message }); return false; }
  }
  async seal(submitted) {
    if (this.opening) await this.opening;
    if (this.task) await this.task;
    try { await this.store.seal(this.key, this.writer, submitted, this.uuid()); await this.refresh(); }
    catch (error) { this.update({ status: "error", error: error.message }); }
  }
  async reset() {
    if (this.task) await this.task;
    try {
      await this.store.reset(this.key, this.writer); this.clearJournal(); this.dirty = false; this.conflictId = null; this.revision = 0;
      if (this.initialized) await this.refresh(); else await this.initialize();
    } catch (error) { this.update({ status: "error", error: error.message }); }
  }
  dispose() {
    this.disposed = true; this.unsubscribe?.(); this.listeners.clear();
  }
}
