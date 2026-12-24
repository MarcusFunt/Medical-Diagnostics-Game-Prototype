const dbPattern = /^[a-f0-9]{32}$/;
const labels = new Set(["DX-A", "DX-B"]);
const reviewKey = "medical-game.submission-review.v1";
const clone = value => structuredClone(value);
const sameDraft = (a, b) => !!a && !!b && a.leading === b.leading &&
  a.alternative === b.alternative && (a.concurrent || "") === (b.concurrent || "") &&
  (a.concurrent2 || "") === (b.concurrent2 || "") && a.reasoning === b.reasoning &&
  Array.isArray(a.cited) && Array.isArray(b.cited) &&
  a.cited.length === b.cited.length && a.cited.every((id, i) => id === b.cited[i]);

function freeze(value) {
  if (value && typeof value === "object" && !Object.isFrozen(value)) {
    Object.freeze(value);
    for (const child of Object.values(value)) freeze(child);
  }
  return value;
}

export function makeReview(databaseId, projection, draft) {
  if (!dbPattern.test(databaseId) || !projection || projection.status !== "active" ||
      projection.data?.continuation_status === "restore_blocked" ||
      typeof projection.target_id !== "string" || !projection.target_id ||
      !Number.isSafeInteger(projection.revision) || projection.revision < 0)
    throw Error("The encounter cannot be submitted.");
  const clinical = projection.data?.clinical;
  const allowed = clinical ? new Set(clinical.diagnosis_catalog.map(item => item.id)) : labels;
  const concurrent = draft?.concurrent || "";
  const concurrent2 = draft?.concurrent2 || "";
  const chosen = [draft?.leading, draft?.alternative, concurrent, concurrent2].filter(Boolean);
  if (!draft || !allowed.has(draft.leading) || (draft.alternative && !allowed.has(draft.alternative)) ||
      (concurrent && (!clinical || !allowed.has(concurrent))) ||
      (concurrent2 && (!clinical || !concurrent || !allowed.has(concurrent2))) || new Set(chosen).size !== chosen.length)
    throw Error("Choose distinct diagnosis labels.");
  if (chosen.includes("unresolved_assessment") &&
      (!["mixed-practice/6","mixed-practice/7","mixed-practice/8","mixed-practice/9","mixed-practice/10","focused-judgment/adrenal/1","focused-judgment/thyroid/1","focused-judgment/nutrition/1"].includes(clinical?.presentation?.practice_version) ||
       draft.leading!=="unresolved_assessment" || chosen.length!==1))
    throw Error("Deferring a diagnosis must be the sole conclusion in clinical judgment practice.");
  if (typeof draft.reasoning !== "string" || draft.reasoning.length > 1200 ||
      !Array.isArray(draft.cited) || draft.cited.length > 64 ||
      !draft.cited.every(id => typeof id === "string") || new Set(draft.cited).size !== draft.cited.length)
    throw Error("The submission draft is invalid.");

  const platform = projection.data?.platform;
  const pulse = projection.data?.pulse_investigations;
  const selectable = !!(platform || pulse || clinical);
  const evidence = [];
  if (selectable) {
    for (const id of draft.cited) {
      if (clinical) {
        const item = clinical.evidence.find(entry => entry.id === id);
        if (!item || !/^[0-9a-f]{64}$/.test(item.sha256 || "") ||
            !Number.isSafeInteger(item.source_ms) || item.source_ms < 0 ||
            !Number.isSafeInteger(item.at_ms) || item.at_ms < item.source_ms || item.at_ms > projection.elapsed_ms)
          throw Error("A selected clinical evidence item is no longer available.");
        const context=item.body?.collection_context;
        if (context !== undefined && (!context || context.kind !== "historical_chart" ||
            (context.days_before_encounter !== null &&
             (!Number.isSafeInteger(context.days_before_encounter) || context.days_before_encounter <= 0))))
          throw Error("The historical evidence context is invalid.");
        evidence.push({ id, label: item.label, acquiredAt: item.source_ms, releasedAt: item.at_ms, checksum: item.sha256,
          ...(context === undefined ? {} : {historicalDaysBefore: context.days_before_encounter}) });
        continue;
      }
      const trace = pulse?.orders?.find(item => item.status === "released" && item.artifact?.artifact_id === id);
      const artifact = platform?.artifacts.find(item => item.artifact_id === id) || trace?.artifact;
      const order = platform?.orders.find(item => item.status === "released" && item.artifact_ids?.includes(id)) || trace;
      const supported = artifact && ((artifact.format === "f32le" &&
        ["waveform", "ecg", "eeg", "emg", "spirometry"].includes(artifact.modality)) ||
        (artifact.format === "u16le-volume" && artifact.modality === "image") ||
        (artifact.format === "u16le-cine" && artifact.modality === "echo"));
      if (!supported || !order ||
          !/^[0-9a-f]{64}$/.test(artifact.sha256 || "") ||
          !Number.isSafeInteger(artifact.acquired_at_ms) || artifact.acquired_at_ms < 0 ||
          !Number.isSafeInteger(artifact.released_at_ms) || artifact.released_at_ms < artifact.acquired_at_ms ||
          artifact.released_at_ms > projection.elapsed_ms)
        throw Error("A selected evidence item is no longer released. Review the evidence selection.");
      evidence.push({ id, label: order.investigation_id || order.trace_id, acquiredAt: artifact.acquired_at_ms ?? null,
        releasedAt: artifact.released_at_ms ?? null, checksum: artifact.sha256 ?? null });
    }
  } else if (draft.cited.length) {
    throw Error("This encounter has no selectable artifact evidence.");
  }
  const outstanding = platform
    ? platform.orders.filter(order => ["ordered", "pending", "processing"].includes(order.status))
      .map(order => ({ id: order.order_id, label: order.investigation_id, status: order.status }))
    : Object.entries(projection.data?.orders || {})
      .filter(([, order]) => ["ordered", "collecting", "processing", "ready_withheld"].includes(order.status))
      .map(([id, order]) => ({ id, label: id, status: order.status }));
  for (const order of clinical?.orders || []) {
    if (["ordered", "processing"].includes(order.status))
      outstanding.push({ id: order.order_id, label: order.test_id, status: order.status });
  }
  for (const order of pulse?.orders || []) {
    if (["ordered", "processing"].includes(order.status))
      outstanding.push({ id: order.order_id, label: order.trace_id, status: order.status });
  }
  const labOrders = projection.data?.laboratory?.orders || [];
  if (!Array.isArray(labOrders)) throw Error("Laboratory evidence is invalid.");
  const laboratoryEvidence = [];
  for (const order of labOrders) {
    if (["ordered", "processing"].includes(order.status)) {
      outstanding.push({ id: order.order_id, label: "Pulse laboratory", status: order.status });
    } else if (order.status === "released") {
      if (!["pulse-basic-v1", "pulse-chemistry-v1", "pulse-gas-v1", "pulse-hemodynamics-v1"].includes(order.panel_id) || typeof order.order_id !== "string" ||
          !/^[0-9a-f]{64}$/.test(order.sha256 || "") ||
          !Number.isSafeInteger(order.source_revision) || order.source_revision < 0 ||
          order.source_revision > projection.revision || !Number.isSafeInteger(order.source_time_ms) ||
          order.source_time_ms < 0 || !Number.isSafeInteger(order.released_at_ms) ||
          order.released_at_ms < order.source_time_ms || order.released_at_ms > projection.elapsed_ms)
        throw Error("Laboratory evidence is invalid.");
      laboratoryEvidence.push({ id: order.order_id, sourceAt: order.source_time_ms,
        releasedAt: order.released_at_ms, checksum: order.sha256 });
    }
  }
  const automaticEvidence = selectable ? [] : Object.entries(projection.data?.released_results || {})
    .map(([id, result]) => ({ id, releasedAt: result.released_at_ms ?? null }));
  return freeze(clone({
    binding: { databaseId, playthroughId: projection.target_id, revision: projection.revision },
    elapsedMs: projection.elapsed_ms, draft, evidence, automaticEvidence, laboratoryEvidence, outstanding,
    payload: { leading_diagnosis: draft.leading,
      differential: draft.alternative ? [draft.leading, draft.alternative] : [draft.leading],
      reasoning: draft.reasoning, ...(clinical ? { concurrent_diagnoses: [concurrent, concurrent2].filter(Boolean) } : {}),
      ...(selectable ? { evidence_ids: [...draft.cited] } : {}) },
  }));
}

export function reviewIsCurrent(review, databaseId, projection, draft) {
  return !!review && !!projection && projection.status === "active" &&
    projection.data?.continuation_status !== "restore_blocked" &&
    review.binding.databaseId === databaseId && review.binding.playthroughId === projection.target_id &&
    review.binding.revision === projection.revision && sameDraft(review.draft, draft);
}

// Review intent belongs to this tab. The authority projection and durable draft
// must still agree before the review can be shown again after a reload.
export function rememberReview(storage, review) {
  try { storage.setItem(reviewKey, JSON.stringify({ schema: 1, binding: review.binding, draft: review.draft })); }
  catch { /* The durable draft remains available without restoring navigation. */ }
}
export function forgetReview(storage) {
  try { storage.removeItem(reviewKey); } catch { /* Storage may be unavailable. */ }
}
export function recoverReview(storage, databaseId, projection, draft) {
  try {
    const raw = storage.getItem(reviewKey);
    if (raw === null) return { review: null, stale: false };
    const saved = JSON.parse(raw);
    if (saved.schema === 1 && reviewIsCurrent(saved, databaseId, projection, draft))
      return { review: makeReview(databaseId, projection, draft), stale: false };
  } catch { /* An unreadable review must be prepared again. */ }
  forgetReview(storage);
  return { review: null, stale: true };
}
