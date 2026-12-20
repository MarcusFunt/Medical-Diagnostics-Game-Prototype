const dbPattern = /^[a-f0-9]{32}$/;
const labels = new Set(["DX-A", "DX-B"]);
const reviewKey = "medical-game.submission-review.v1";
const clone = value => structuredClone(value);
const sameDraft = (a, b) => !!a && !!b && a.leading === b.leading &&
  a.alternative === b.alternative && a.reasoning === b.reasoning &&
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
  if (!draft || !labels.has(draft.leading) ||
      (draft.alternative !== "" && (!labels.has(draft.alternative) || draft.alternative === draft.leading)))
    throw Error("Choose distinct diagnosis labels.");
  if (typeof draft.reasoning !== "string" || draft.reasoning.length > 1200 ||
      !Array.isArray(draft.cited) || draft.cited.length > 64 ||
      !draft.cited.every(id => typeof id === "string") || new Set(draft.cited).size !== draft.cited.length)
    throw Error("The submission draft is invalid.");

  const platform = projection.data?.platform;
  const evidence = [];
  if (platform) {
    for (const id of draft.cited) {
      const artifact = platform.artifacts.find(item => item.artifact_id === id);
      const order = platform.orders.find(item => item.status === "released" && item.artifact_ids?.includes(id));
      if (!artifact || artifact.modality !== "waveform" || !order)
        throw Error("A selected evidence item is no longer released. Review the evidence selection.");
      evidence.push({ id, label: order.investigation_id, acquiredAt: artifact.acquired_at_ms ?? null,
        releasedAt: artifact.released_at_ms ?? null, checksum: artifact.sha256 ?? null });
    }
  } else if (draft.cited.length) {
    throw Error("This encounter has no selectable waveform evidence.");
  }
  const outstanding = platform
    ? platform.orders.filter(order => ["ordered", "pending", "processing"].includes(order.status))
      .map(order => ({ id: order.order_id, label: order.investigation_id, status: order.status }))
    : Object.entries(projection.data?.orders || {})
      .filter(([, order]) => ["ordered", "collecting", "processing", "ready_withheld"].includes(order.status))
      .map(([id, order]) => ({ id, label: id, status: order.status }));
  const automaticEvidence = platform ? [] : Object.entries(projection.data?.released_results || {})
    .map(([id, result]) => ({ id, releasedAt: result.released_at_ms ?? null }));
  return freeze(clone({
    binding: { databaseId, playthroughId: projection.target_id, revision: projection.revision },
    elapsedMs: projection.elapsed_ms, draft, evidence, automaticEvidence, outstanding,
    payload: { leading_diagnosis: draft.leading,
      differential: draft.alternative ? [draft.leading, draft.alternative] : [draft.leading],
      reasoning: draft.reasoning, ...(platform ? { evidence_ids: [...draft.cited] } : {}) },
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
