/** Read-only presentation of an authority-issued clinical debrief. */
const strings = value => Array.isArray(value) ? [...new Set(value.filter(x => typeof x === "string" && x.trim()))] : [];
const record = value => value !== null && typeof value === "object" && !Array.isArray(value);
const title = value => value.replaceAll("_", " ");

const STATUS = {
  correct: "Reference match", appropriate_uncertainty: "Appropriate uncertainty", partial: "Partial",
  incorrect: "Different from reference", supported: "Supported", insufficient: "Insufficient",
  none_cited: "No evidence cited", not_assessed: "Not assessed", core_released: "Core workup released",
  incomplete: "Incomplete", covers_reference: "Covers reference", recorded_unassessed: "Recorded, not assessed",
  not_recorded: "Not recorded",
};
const DIMENSIONS = {
  diagnostic_accuracy: "Diagnostic conclusion", evidence_binding: "Support from cited evidence",
  test_selection: "Investigation completion", differential_quality: "Differential coverage", reasoning: "Written reasoning",
};
const lookup = (table, key, fallback) => Object.hasOwn(table, key) ? table[key] : fallback;

export function debriefView(projection) {
  if (projection?.status !== "encounter_complete" || !record(projection.data?.clinical) ||
      !record(projection.data?.debrief)) return null;
  const c = projection.data.clinical, d = projection.data.debrief;
  const labels = new Map((Array.isArray(c.investigations) ? c.investigations : [])
    .filter(x => record(x) && typeof x.id === "string" && typeof x.label === "string").map(x => [x.id, x.label]));
  const diagnoses = new Map((Array.isArray(c.diagnosis_catalog) ? c.diagnosis_catalog : [])
    .filter(x => record(x) && typeof x.id === "string" && typeof x.label === "string").map(x => [x.id, x.label]));
  const evidence = new Map((Array.isArray(c.evidence) ? c.evidence : [])
    .filter(x => record(x) && typeof x.id === "string").map(x => [x.id, x]));
  const rows = [], seen = new Set();
  for (const item of Array.isArray(d.key_evidence) ? d.key_evidence : []) {
    if (!record(item) || typeof item.item_id !== "string" || seen.has(item.item_id) || typeof item.cited !== "boolean") continue;
    seen.add(item.item_id);
    rows.push({ id: item.item_id, label: typeof item.observation === "string" ? item.observation : item.item_id,
      cited: item.cited, evidence: evidence.get(item.item_id) || null });
  }
  const dimensions = record(d.dimensions) ? d.dimensions : {};
  const summary = Object.entries(dimensions).filter(([,v]) => record(v) && typeof v.status === "string")
    .map(([key,v]) => ({ key, label: lookup(DIMENSIONS, key, title(key)), status: v.status,
      display: lookup(STATUS, v.status, title(v.status)) }));
  const binding = record(dimensions.evidence_binding) ? dimensions.evidence_binding : {};
  const workup = record(dimensions.test_selection) ? dimensions.test_selection : {};
  const accuracy = record(dimensions.diagnostic_accuracy) ? dimensions.diagnostic_accuracy : {};
  const missingTests = strings(workup.missing_released).map(id => ({ id, label: labels.get(id) || title(id) }));
  const raw = record(projection.data.submission) ? projection.data.submission : null;
  const diagnosisLabel = id => diagnoses.get(id) || title(id);
  const submitted = raw && typeof raw.leading_diagnosis === "string" && raw.leading_diagnosis
    ? { leading: diagnosisLabel(raw.leading_diagnosis), concurrent: strings(raw.concurrent_diagnoses).map(diagnosisLabel),
      differential: strings(raw.differential).map(diagnosisLabel),
      reasoning: typeof raw.reasoning === "string" ? raw.reasoning : "" } : null;
  const deferral = accuracy.deferred===true ? {
    status: typeof accuracy.status === "string" ? accuracy.status : "not_assessed",
    explanation: typeof accuracy.explanation === "string" ? accuracy.explanation : "",
    supported: strings(accuracy.available_supported_conclusions).map(diagnosisLabel),
    missingCore: strings(accuracy.missing_cited_core).map(id=>labels.get(id)||title(id)),
    missingExams: strings(accuracy.missing_cited_examinations),
    historyTopics: Number.isSafeInteger(accuracy.grounded_history_topics)&&accuracy.grounded_history_topics>=0 ? accuracy.grounded_history_topics : null,
  } : null;
  const next = [];
  if (["partial", "insufficient", "none_cited"].includes(binding.status))
    next.push("Review the evidence requirements and compare them with the observations you cited.");
  if (workup.status === "incomplete") next.push("Review which core investigations were still unreleased at submission.");
  if (accuracy.status === "appropriate_uncertainty")
    next.push("Keep the conclusion at the level supported by the available observations.");
  return { summary, rows, missingTests, submitted, deferral, citedFindings: strings(binding.cited_findings),
    missingFindings: strings(binding.missing_findings), interpretation: typeof binding.interpretation === "string" ? binding.interpretation : "",
    missingDiagnoses: strings(accuracy.missed).map(id => diagnoses.get(id) || title(id)), next };
}
