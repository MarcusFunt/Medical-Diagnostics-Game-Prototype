import test from "node:test";
import assert from "node:assert/strict";
import { DraftSession, draftKey, emptyDraft, sameSubmittedDraft } from "./drafts.mjs";

const db = "a".repeat(32), otherDb = "b".repeat(32);
const key = draftKey(db, "play-1");
function journal() {
  const values = new Map();
  return { getItem: k => values.get(k) ?? null, setItem: (k, v) => values.set(k, v),
    removeItem: k => values.delete(k) };
}
// The same atomic contract as the IndexedDB transactions, with deterministic failures.
class MemoryStore {
  records = new Map(); conflicts = new Map(); listeners = new Set(); fail = false;
  subscribe(fn) { this.listeners.add(fn); return () => this.listeners.delete(fn); }
  notify(k) { for (const fn of this.listeners) fn(k); }
  async read(k) {
    if (this.fail) throw Error("storage unavailable");
    return structuredClone({ record: this.records.get(k) ?? null,
      conflicts: [...this.conflicts.values()].filter(c => c.key === k) });
  }
  async save(k, revision, draft, writer, id) {
    if (this.fail) throw Error("storage unavailable");
    const current = this.records.get(k);
    if ((current?.revision ?? 0) !== revision || current?.status === "submitted") {
      this.conflicts.set(id, structuredClone({ id, key: k, baseRevision: revision, draft, writer }));
      this.notify(k);
      return false;
    }
    this.records.set(k, structuredClone({ schema: 1, revision: revision + 1,
      status: "draft", draft, writer }));
    this.notify(k);
    return true;
  }
  async resolve(k, id, revision, keep, writer) {
    const conflict = this.conflicts.get(id), current = this.records.get(k);
    if (!conflict || conflict.key !== k) return false;
    if (keep && ((current?.revision ?? 0) !== revision || current?.status === "submitted")) return false;
    if (keep) this.records.set(k, structuredClone({ schema: 1, revision: revision + 1,
      status: "draft", draft: conflict.draft, writer }));
    this.conflicts.delete(id); this.notify(k); return true;
  }
  async seal(k, writer, submitted, id) {
    const current = this.records.get(k);
    if (current?.status === "submitted") return;
    const finalDraft = submitted ?? current?.draft ?? emptyDraft();
    if (current && !sameSubmittedDraft(current.draft, finalDraft))
      this.conflicts.set(id, structuredClone({ id, key: k, baseRevision: current.revision,
        draft: current.draft, writer: current.writer }));
    this.records.set(k, structuredClone({ schema: 1, revision: (current?.revision ?? 0) + 1,
      status: "submitted", draft: finalDraft, writer }));
    this.notify(k);
  }
  async reset(k, writer) {
    const revision = this.records.get(k)?.revision ?? 0;
    this.records.set(k, { schema: 1, revision: revision + 1, status: "draft", draft: emptyDraft(), writer });
    for (const [id, conflict] of this.conflicts) if (conflict.key === k) this.conflicts.delete(id);
    this.notify(k);
  }
}
function session(store, k = key, j = journal()) {
  let n = 0, writer = crypto.randomUUID();
  return new DraftSession({ store, key: k, journal: j, writer, uuid: () => writer + "-" + (++n) });
}
const draft = reasoning => ({ leading: "DX-A", alternative: "DX-B", reasoning, cited: ["artifact-1"] });

test("a full draft survives reload and is scoped to the database and encounter", async () => {
  const store = new MemoryStore(), j = journal(), first = session(store, key, j);
  await first.open();
  first.edit(draft("Saved reasoning"));
  assert.equal(await first.flush(), true);
  first.dispose();
  const restored = session(store, key, j);
  await restored.open();
  assert.deepEqual(restored.getSnapshot().draft, draft("Saved reasoning"));
  const changedDb = session(store, draftKey(otherDb, "play-1"));
  const otherPlay = session(store, draftKey(db, "play-2"));
  await changedDb.open(); await otherPlay.open();
  assert.deepEqual(changedDb.getSnapshot().draft, emptyDraft());
  assert.deepEqual(otherPlay.getSnapshot().draft, emptyDraft());
  restored.dispose(); changedDb.dispose(); otherPlay.dispose();
});

test("simultaneous edits retain both drafts until a choice is made", async () => {
  const store = new MemoryStore(), a = session(store), b = session(store);
  await a.open(); await b.open();
  a.edit(draft("First tab")); b.edit(draft("Second tab"));
  await Promise.all([a.flush(), b.flush()]);
  await a.refresh(); await b.refresh();
  const view = a.getSnapshot();
  assert.equal(view.status, "conflict");
  assert.equal(view.conflicts.length, 1);
  assert.deepEqual(new Set([view.draft.reasoning, view.conflicts[0].draft.reasoning]),
    new Set(["First tab", "Second tab"]));
  assert.equal(await a.resolve(view.conflicts[0].id, true), true);
  assert.equal(a.getSnapshot().status, "ready");
  assert.equal(a.getSnapshot().draft.reasoning, view.conflicts[0].draft.reasoning);
  a.dispose(); b.dispose();
});

test("failed persistence keeps a recoverable journal and retries without losing edits", async () => {
  const store = new MemoryStore(), j = journal(), first = session(store, key, j);
  await first.open();
  store.fail = true; first.edit(draft("Not yet saved"));
  assert.equal(await first.flush(), false);
  assert.equal(first.getSnapshot().status, "error");
  first.dispose(); store.fail = false;
  const restored = session(store, key, j);
  await restored.open();
  assert.equal(await restored.flush(), true);
  assert.deepEqual(restored.getSnapshot().draft, draft("Not yet saved"));
  restored.dispose();
});

test("failed browser storage retains the unsaved draft in memory for recovery", async () => {
  const store = new MemoryStore(), unavailable = { getItem: () => null,
    setItem: () => { throw Error("quota exceeded"); }, removeItem: () => {} };
  const a = session(store, key, unavailable); await a.open();
  store.fail = true; a.edit(draft("Recover this text"));
  assert.equal(await a.flush(), false);
  assert.equal(a.hasUnsavedChanges(), true);
  assert.equal(a.getSnapshot().draft.reasoning, "Recover this text");
  store.fail = false; assert.equal(await a.retry(), true);
  assert.equal(a.hasUnsavedChanges(), false);
  assert.equal((await store.read(key)).record.draft.reasoning, "Recover this text");
  a.dispose();
});

test("a submitted encounter seals drafts and preserves conflicting copies", async () => {
  const store = new MemoryStore(), a = session(store), b = session(store);
  await a.open(); await b.open();
  a.edit(draft("Submitted")); b.edit(draft("Other tab"));
  await Promise.all([a.flush(), b.flush()]);
  await a.seal();
  await b.refresh();
  const view = b.getSnapshot();
  assert.equal(view.status, "conflict");
  assert.equal(view.submitted, true);
  assert.equal(view.conflicts.length, 1);
  assert.equal(await b.resolve(view.conflicts[0].id, true), false);
  assert.equal(await b.resolve(view.conflicts[0].id, false), true);
  assert.equal(b.getSnapshot().status, "submitted");
  assert.equal(b.edit(draft("Too late")), false);
  a.dispose(); b.dispose();
});

test("an edit during the final storage read is not overwritten or stranded", async () => {
  const store = new MemoryStore(), a = session(store);
  await a.open();
  const read = store.read.bind(store);
  let hold = true, release, entered;
  const waiting = new Promise(resolve => { entered = resolve; });
  const gate = new Promise(resolve => { release = resolve; });
  store.read = async key => {
    const value = await read(key);
    if (hold) { hold = false; entered(); await gate; }
    return value;
  };
  a.edit(draft("First edit"));
  await waiting;
  a.edit(draft("Later edit"));
  release();
  assert.equal(await a.flush(), true);
  assert.equal(a.getSnapshot().draft.reasoning, "Later edit");
  assert.equal((await read(key)).record.draft.reasoning, "Later edit");
  a.dispose();
});

test("empty optional diagnosis fields do not make a submitted draft conflict", async () => {
  const store = new MemoryStore(), a = session(store);
  const submitted = {leading:"unresolved_assessment",alternative:"",reasoning:"",cited:[]};
  const local = {...submitted,concurrent:"",concurrent2:""};
  assert.equal(sameSubmittedDraft(local,submitted),true);
  assert.equal(sameSubmittedDraft({...local,concurrent:"anaemia"},submitted),false);
  assert.equal(sameSubmittedDraft({...local,reasoning:"extra thought"},submitted),false);
  assert.equal(sameSubmittedDraft({...local,cited:["evidence-1"]},submitted),false);
  await a.open(); a.edit(local); await a.flush();
  await a.seal(submitted);
  const view=a.getSnapshot();
  assert.equal(view.status,"submitted");
  assert.deepEqual(view.conflicts,[]);
  assert.deepEqual(view.draft,submitted);
  a.dispose();
});

test("the authority's submitted draft is retained alongside a later local edit", async () => {
  const store = new MemoryStore(), a = session(store);
  await a.open(); a.edit(draft("Later local edit")); await a.flush();
  await a.seal(draft("Actually submitted"));
  const view = a.getSnapshot();
  assert.equal(view.submitted, true);
  assert.equal(view.draft.reasoning, "Actually submitted");
  assert.equal(view.conflicts[0].draft.reasoning, "Later local edit");
  a.dispose();
});

test("an unreadable journal requires an explicit reset and propagates the new revision", async () => {
  const store = new MemoryStore(), a = session(store), j = journal();
  await a.open(); a.edit(draft("Existing draft")); await a.flush();
  const journalKey = "medical-game.draft-journal.v1:" + key;
  j.setItem(journalKey, "{broken");
  const b = session(store, key, j); await b.open();
  assert.equal(b.getSnapshot().status, "error");
  assert.equal(await b.retry(), false);
  assert.equal(b.getSnapshot().status, "error");
  await b.reset(); await a.refresh();
  assert.equal(b.getSnapshot().status, "ready");
  assert.deepEqual(a.getSnapshot().draft, emptyDraft());
  assert.equal(j.getItem(journalKey), null);
  a.dispose(); b.dispose();
});

test("an older refresh cannot replace a newer snapshot", async () => {
  const store = new MemoryStore(), a = session(store);
  await a.open(); a.edit(draft("Original")); await a.flush();
  const read = store.read.bind(store);
  let release, entered, hold = true;
  const waiting = new Promise(resolve => { entered = resolve; });
  const gate = new Promise(resolve => { release = resolve; });
  store.read = async k => {
    const value = await read(k);
    if (hold) { hold = false; entered(); await gate; }
    return value;
  };
  const old = a.refresh(); await waiting;
  await store.save(key, 1, draft("Newer"), "other", "conflict-id");
  await a.refresh(); release(); await old;
  assert.equal(a.getSnapshot().draft.reasoning, "Newer");
  a.dispose();
});

test("all clinical diagnoses can be saved and restored in drafts", async () => {
  const store = new MemoryStore(), first = session(store);
  await first.open();
  for (const diagnosis of ["anemia_of_inflammation", "volume_depletion", "hyperglycemia"]) {
    const value = { leading: "iron_deficiency_anemia", alternative: "", concurrent: diagnosis,
      reasoning: "Evidence", cited: [] };
    assert.equal(first.edit(value), true);
    assert.equal(await first.flush(), true);
    const restored = session(store);
    await restored.open();
    assert.deepEqual(restored.getSnapshot().draft, value);
    restored.dispose();
  }
  first.dispose();
});

test("new authority-issued diagnosis identifiers survive draft persistence without a hardcoded catalog", async () => {
  const store=new MemoryStore(), first=session(store);
  await first.open();
  const values={leading:"renal_dysfunction_unspecified",alternative:"future_model_diagnosis",
    concurrent:"acute_tubular_injury",reasoning:"Fictional evidence",cited:[]};
  assert.equal(first.edit(values),true);
  assert.equal(await first.flush(),true);
  const restored=session(store);
  await restored.open();
  assert.deepEqual(restored.getSnapshot().draft,values);
  assert.throws(()=>restored.edit({...values,leading:"<script>"}),/unreadable/i);
  assert.throws(()=>restored.edit({...values,leading:"a".repeat(65)}),/unreadable/i);
  assert.throws(()=>restored.edit({...values,leading:"future\n"}),/unreadable/i);
  first.dispose();restored.dispose();
});
