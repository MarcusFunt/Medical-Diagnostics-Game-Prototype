const DIMENSION_LABELS = {
  diagnostic_accuracy: "Diagnostic accuracy",
  differential_quality: "Differential quality",
  test_selection: "Test selection",
  unnecessary_testing: "Unnecessary testing",
  interpretation: "Interpretation",
  explanation: "Explanation",
  reasoning: "Reasoning",
};

const FIELD_LABELS = {
  leading_diagnosis: "Submitted leading diagnosis",
  reference_order: "Fixture reference order",
  required: "Required investigations",
  selected: "Selected investigations",
  items: "Investigations",
  evidence_link: "Evidence link",
  acquisition_id: "Acquisition ID",
  item_id: "Investigation",
  observation: "Finding",
  value: "Value",
  quality: "Quality",
  samples: "Samples",
  sample_offsets: "Sample offsets",
  reasoning_discussed: "Reasoning discussed uncertainty",
  reference_limit: "Reference limit",
};

export function resetSessionScopedDrafts(previousPlayId, nextPlayId, forms) {
  if (previousPlayId === nextPlayId) return false;
  for (const form of forms) form?.reset();
  return true;
}

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, character => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[character]);
}

function humanize(value) {
  return String(value ?? "Not recorded").replaceAll("_", " ");
}

function fieldLabel(key) {
  return FIELD_LABELS[key] || humanize(key).replace(/\b\w/g, letter => letter.toUpperCase());
}

function displayValue(value) {
  if (Array.isArray(value)) return value.length ? value.map(displayValue).join(", ") : "None";
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (value == null || value === "") return "Not recorded";
  if (typeof value === "object") {
    return Object.entries(value).map(([key, nested]) => `${fieldLabel(key)}: ${displayValue(nested)}`).join("; ");
  }
  return humanize(value);
}

function fieldsHtml(values) {
  if (!values || typeof values !== "object") return "";
  const rows = Object.entries(values).map(([key, value]) =>
    `<div><dt>${escapeHtml(fieldLabel(key))}</dt><dd>${escapeHtml(displayValue(value))}</dd></div>`).join("");
  return rows ? `<dl class="debrief-details">${rows}</dl>` : "";
}

function renderDimensions(dimensions) {
  if (!dimensions || typeof dimensions !== "object") {
    return '<p class="muted">No rubric dimensions were recorded.</p>';
  }
  const sections = Object.entries(dimensions).map(([key, fields]) => {
    const details = fields && typeof fields === "object" ? { ...fields } : {};
    const status = details.status;
    delete details.status;
    const label = DIMENSION_LABELS[key] || fieldLabel(key);
    return `<section class="debrief-dimension" aria-label="${escapeHtml(label)}">
      <h5>${escapeHtml(label)}</h5>
      <p class="dimension-status"><strong>Status:</strong> ${escapeHtml(displayValue(status))}</p>
      ${fieldsHtml(details)}
    </section>`;
  }).join("");
  return sections || '<p class="muted">No rubric dimensions were recorded.</p>';
}

function renderEvidence(evidence) {
  if (!Array.isArray(evidence) || evidence.length === 0) {
    return '<p class="muted">No released evidence was included in the debrief.</p>';
  }
  return `<ul class="debrief-list">${evidence.map(item => {
    const details = { ...item };
    const title = details.observation || `${details.item_id || "Investigation"} evidence`;
    delete details.observation;
    return `<li><strong>${escapeHtml(title)}</strong>${fieldsHtml(details)}</li>`;
  }).join("")}</ul>`;
}

function renderInterpretationAids(aids) {
  if (!Array.isArray(aids) || aids.length === 0) {
    return '<p class="muted">No interpretation aid was recorded.</p>';
  }
  return `<ul class="debrief-list">${aids.map((aid, index) => {
    const details = {
      assessment_status: aid?.assessment?.status,
      explanation_status: aid?.explanation_status,
      delivered_at_ms: aid?.delivered_at_ms,
    };
    return `<li><strong>Interpretation request ${index + 1}</strong>${fieldsHtml(details)}</li>`;
  }).join("")}</ul>`;
}

function renderReview(review) {
  if (review?.status === "prompted") {
    return `<section class="debrief-section" aria-labelledby="case-review-heading">
      <h4 id="case-review-heading">Case-quality review</h4>
      <p>This rating applies to the fictional software fixture, not to medical accuracy.</p>
      <form id="review-form">
        <label>Case quality rating
          <select name="rating">
            <option value="5">5 — Very clear</option><option value="4">4 — Clear</option>
            <option value="3">3 — Mixed</option><option value="2">2 — Confusing</option>
            <option value="1">1 — Unusable</option>
          </select>
        </label>
        <label>Comment<textarea name="comment" maxlength="400" rows="2"></textarea></label>
        <div class="review-actions"><button type="submit">Save review</button>
          <button type="button" id="skip-review" class="ghost">Skip review</button></div>
      </form>
    </section>`;
  }
  const status = review?.status || "complete";
  const saved = review?.rating == null ? "" : `<p>Rating: ${escapeHtml(displayValue(review.rating))} of 5.</p>`;
  const comment = review?.comment ? `<p>${escapeHtml(review.comment)}</p>` : "";
  return `<section class="debrief-section" aria-labelledby="case-review-heading">
    <h4 id="case-review-heading">Case-quality review</h4>
    <p role="status">Post-case review: ${escapeHtml(humanize(status))}</p>${saved}${comment}
  </section>`;
}

export function resolveSessionSelection(state, requestedPlay) {
  const requested = typeof requestedPlay === "string" ? requestedPlay.trim() : "";
  if (!requested) return { projection: null, playId: "", missing: false };
  const projection = state?.projection;
  if (projection?.target_id === requested) {
    return { projection, playId: requested, missing: false };
  }
  return { projection: null, playId: "", missing: true };
}

export function sessionNotice(selection) {
  if (!selection || selection.missing) return null;
  return selection.playId ? "Encounter restored." : "Ready: select a fictional patient.";
}

export function inspectionAriaLabel(itemId) {
  return `Inspect released result for investigation ${String(itemId ?? "").trim() || "unknown"}`;
}

export function savedSessionAriaLabel(caseId, status, elapsed, index) {
  const ordinal = Number.isInteger(index) && index >= 0 ? index + 1 : 1;
  return "Open saved " + String(caseId ?? "case") + " encounter " + ordinal +
    ", " + String(status ?? "status unknown") + ", " + String(elapsed ?? "time unknown");
}

export function renderDebriefHtml(data, elapsedMs) {
  const debrief = data?.debrief || {};
  const dimensions = debrief.dimensions || {};
  const evidence = debrief.key_evidence || [];
  const alternatives = debrief.valid_alternative_reasoning || [];
  const time = Number.isFinite(elapsedMs) ? `${(elapsedMs / 1000).toFixed(1)} s` : "Not recorded";
  const submitted = data?.submission?.leading_diagnosis || "Not recorded";
  const rubric = debrief.rubric_version ? `Fixture rubric: ${humanize(debrief.rubric_version)}` : "Fictional fixture rubric";
  const alternativeHtml = Array.isArray(alternatives) && alternatives.length
    ? `<ul class="debrief-list">${alternatives.map(value => `<li>${escapeHtml(value)}</li>`).join("")}</ul>`
    : '<p class="muted">No valid alternative-reasoning note was recorded.</p>';

  return `<h3>Encounter complete</h3>
    <p><strong>Submitted diagnosis:</strong> ${escapeHtml(submitted)}</p>
    <p><strong>Clinical time:</strong> frozen at ${escapeHtml(time)}.</p>
    <section class="debrief-section" aria-labelledby="rubric-heading">
      <h4 id="rubric-heading">Feedback dimensions</h4><p class="muted">${escapeHtml(rubric)}; not a medical score.</p>
      <div class="debrief-grid">${renderDimensions(dimensions)}</div>
    </section>
    <section class="debrief-section" aria-labelledby="evidence-heading">
      <h4 id="evidence-heading">Evidence considered</h4>${renderEvidence(evidence)}
    </section>
    <section class="debrief-section" aria-labelledby="alternative-heading">
      <h4 id="alternative-heading">Alternative reasoning</h4>${alternativeHtml}
    </section>
    <section class="debrief-section" aria-labelledby="uncertainty-heading">
      <h4 id="uncertainty-heading">Uncertainty and limitations</h4>${fieldsHtml(debrief.uncertainty || {})}
    </section>
    <section class="debrief-section" aria-labelledby="aid-heading">
      <h4 id="aid-heading">Interpretation aids</h4>${renderInterpretationAids(debrief.interpretation_aids || [])}
    </section>
    ${renderReview(data?.review || {})}`;
}
