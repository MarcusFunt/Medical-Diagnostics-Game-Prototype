import dataset from "../../fixtures/engineering/platform-v1.json" with { type: "json" };

export const labels = {
  heart_rate: "Heart rate",
  systolic_pressure: "Systolic pressure",
  diastolic_pressure: "Diastolic pressure",
  respiratory_rate: "Respiratory rate",
};
export const unitLabels = { "1/min": "per min", "mm[Hg]": "mmHg" };
export const profiles = dataset.profiles.map(p => ({
  id: p.profile_id, label: p.profile_id === "engineering-rest" ? "Resting fixture" : "Respiratory fixture",
}));
const profile = id => dataset.profiles.find(p => p.profile_id === id);
const rules = () => Object.fromEntries(dataset.providers.flatMap(p => p.inputs.map(r => [r.code, r])));
const inputRules = rules();

export function initialState(mode = "clinical") {
  if (!["clinical", "sandbox"].includes(mode)) throw Error("Unknown preview mode");
  return { mode, section: "overview", profileId: profiles[0].id, revision: 0, timeMs: 0,
    values: Object.fromEntries(profile(profiles[0].id).initial_parameters.map(p => [p.code, p.value])),
    running: false, monitor: false, notice: "" };
}
export function reduce(state, action) {
  if (action.type === "section" && state.mode === "clinical" && ["overview", "results"].includes(action.value))
    return { ...state, section: action.value, monitor: false, notice: "" };
  if (action.type === "profile" && profile(action.value)) {
    const values = Object.fromEntries(profile(action.value).initial_parameters.map(p => [p.code, p.value]));
    return { ...state, profileId: action.value, values, revision: 0, timeMs: 0, running: false, monitor: false, notice: "" };
  }
  if (action.type === "monitor") return { ...state, monitor: !state.monitor };
  if (state.mode !== "sandbox") return state;
  if (action.type === "reset") return initialState("sandbox");
  if (action.type === "run") return { ...state, running: true, notice: "" };
  if (action.type === "pause") return { ...state, running: false };
  if (action.type === "advance" || (action.type === "tick" && state.running)) {
    const amount = action.type === "tick" ? 1000 : action.value;
    if (!Number.isSafeInteger(amount) || amount <= 0 || state.timeMs + amount > 900000)
      return { ...state, running: false, notice: "Preview time limit reached." };
    return { ...state, timeMs: state.timeMs + amount, revision: state.revision + 1, notice: "" };
  }
  if (action.type === "parameter") {
    const rule = inputRules[action.code];
    if (!Object.hasOwn(state.values, action.code) || !rule?.mutable || !Number.isFinite(action.value)
      || action.value < rule.min || action.value > rule.max)
      return { ...state, notice: "Value is outside the supported range." };
    const values = { ...state.values, [action.code]: action.value };
    if (Number.isFinite(values.systolic_pressure) && Number.isFinite(values.diastolic_pressure)
      && values.systolic_pressure <= values.diastolic_pressure)
      return { ...state, notice: "Systolic pressure must exceed diastolic pressure." };
    return { ...state, values,
      revision: state.revision + 1, notice: "Preview parameter updated." };
  }
  return state;
}
export function derive(state) {
  const p = profile(state.profileId);
  const rows = p.initial_parameters.map(q => ({
    code: q.code, label: labels[q.code] || q.code, unit: unitLabels[q.unit] || q.unit,
    value: state.values[q.code], min: inputRules[q.code].min, max: inputRules[q.code].max,
    mutable: inputRules[q.code].mutable,
  }));
  const v = state.values, time = state.timeMs;
  const complete = ["heart_rate", "systolic_pressure", "diastolic_pressure", "respiratory_rate"].every(k => Object.hasOwn(v, k));
  const signal = (id, value, unit) => ({ id, value, unit, source_time_ms: Math.floor(time / 20) * 20,
    status: "available", display_permission: "engineering_demo" });
  const projection = complete ? {
    target_id: "preview-" + state.profileId, revision: state.revision, elapsed_ms: time,
    data: { monitor: { schema: "monitor-packet/1", playthrough_id: "preview-" + state.profileId,
      revision: state.revision, clinical_time_ms: time, source_time_ms: Math.floor(time / 20) * 20,
      status: "engineering_only", clinical_artifact: false, waveform_kind: "PME_synthetic_from_targets",
      clock_mode: "event_driven", signals: [signal("hr", v.heart_rate, "beats/min"),
        signal("sbp", v.systolic_pressure, "mmHg"), signal("dbp", v.diastolic_pressure, "mmHg"),
        signal("rr", v.respiratory_rate, "breaths/min")] } },
  } : null;
  return { rows, projection, identity: { id: p.profile_id, age: p.demographics.age_years,
    sex: p.demographics.sex, version: p.profile_version }, profileLabel: profiles.find(x => x.id === state.profileId).label,
    clock: (time / 1000).toFixed(3) + " s" };
}
