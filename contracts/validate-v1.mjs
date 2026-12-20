import schema from "./platform-v1.schema.json" with { type: "json" };

const defs = schema.$defs;
const keywords = new Set(["$ref", "type", "const", "enum", "properties", "required",
  "additionalProperties", "items", "minItems", "maxItems", "uniqueItems",
  "minLength", "maxLength", "pattern", "minimum", "maximum"]);
const maxSafe = Number.MAX_SAFE_INTEGER;

function checkSubset(node) {
  for (const key of Object.keys(node)) if (!keywords.has(key)) throw Error("Unsupported schema keyword " + key);
  if (node.$ref && (!node.$ref.startsWith("#/$defs/") || !Object.hasOwn(defs, node.$ref.slice(8))))
    throw Error("Invalid schema reference " + node.$ref);
  for (const child of Object.values(node.properties || {})) checkSubset(child);
  if (node.items) checkSubset(node.items);
}
for (const node of Object.values(defs)) checkSubset(node);

function typeMatches(value, kind) {
  switch (kind) {
    case "null": return value === null;
    case "boolean": return typeof value === "boolean";
    case "string": return typeof value === "string";
    case "number": return typeof value === "number" && Number.isFinite(value) && Math.abs(value) <= maxSafe;
    case "integer": return Number.isSafeInteger(value);
    case "array": return Array.isArray(value);
    case "object": return value !== null && typeof value === "object" && !Array.isArray(value)
      && [Object.prototype, null].includes(Object.getPrototypeOf(value));
    default: throw Error("Unknown schema type " + kind);
  }
}

function check(node, value, path, errors) {
  if (node.$ref) return check(defs[node.$ref.slice(8)], value, path, errors);
  const kinds = node.type && (Array.isArray(node.type) ? node.type : [node.type]);
  if (kinds && !kinds.some(k => typeMatches(value, k))) { errors.push(path + ":type"); return; }
  if (Object.hasOwn(node, "const") && value !== node.const) errors.push(path + ":const");
  if (node.enum && !node.enum.includes(value)) errors.push(path + ":enum");
  if (typeof value === "string") {
    if (!value.isWellFormed()) errors.push(path + ":unicode");
    const length = Array.from(value).length;
    if (length < (node.minLength ?? 0) || length > (node.maxLength ?? maxSafe)) errors.push(path + ":length");
    if (node.pattern) {
      const m = new RegExp("^(?:" + node.pattern + ")$", "u").exec(value);
      if (!m || m[0].length !== value.length) errors.push(path + ":pattern");
    }
  } else if (typeof value === "number" && Number.isFinite(value)) {
    if (value < (node.minimum ?? -maxSafe) || value > (node.maximum ?? maxSafe)) errors.push(path + ":range");
  } else if (Array.isArray(value)) {
    if (value.length < (node.minItems ?? 0) || value.length > (node.maxItems ?? maxSafe)) errors.push(path + ":length");
    if (node.uniqueItems) {
      try {
        const keys = value.map(canonicalText);
        if (new Set(keys).size !== keys.length) errors.push(path + ":duplicate");
      } catch { errors.push(path + ":nonportable"); }
    }
    if (node.items) value.forEach((v, i) => check(node.items, v, path + "[" + i + "]", errors));
  } else if (typeMatches(value, "object")) {
    const props = node.properties || {};
    for (const key of node.required || []) if (!Object.hasOwn(value, key)) errors.push(path + "." + key + ":required");
    for (const [key, item] of Object.entries(value)) {
      if (!Object.hasOwn(props, key)) {
        if (node.additionalProperties === false) errors.push(path + "." + key + ":unknown");
      } else check(props[key], item, path + "." + key, errors);
    }
  }
}

function unique(rows, key) { return new Set(rows.map(r => r[key])).size === rows.length; }
function artifactExtensions(v) {
  const errors = [];
  if (v.format === "u16le-cine") {
    const c = v.channels[0], g = v.cine;
    if (v.modality !== "echo" || v.shape.length !== 3 || v.shape[0] < 2 || v.shape.some(n => n > 256) ||
        v.channels.length !== 1 || !c || c.unit !== "1" || c.scale !== 1 || c.offset !== 0 || !g ||
        ["spatial", "sampling", "annotations"].some(k => Object.hasOwn(v, k)) ||
        !Object.hasOwn(v, "sha256") || v.byte_length > 8000000 || v.shape.reduce((a,b) => a*b, 1)*2 !== v.byte_length ||
        g.start_ms + (v.shape[0]-1)*g.frame_interval_ms !== v.acquired_at_ms) errors.push("$:cine_layout");
  } else if (v.format === "u16le-volume") {
    const c = v.channels[0];
    if (v.modality !== "image" || v.shape.length !== 3 || v.shape.some(n => n > 256) ||
        v.channels.length !== 1 || !c || c.unit !== "1" || c.scale !== 1 || c.offset !== 0 ||
        !v.spatial || Object.hasOwn(v, "sampling") || Object.hasOwn(v, "annotations") ||
        !Object.hasOwn(v, "sha256") || v.byte_length > 8000000 || v.shape.reduce((a,b) => a*b, 1)*2 !== v.byte_length)
      errors.push("$:volume_layout");
  } else {
    if (Object.hasOwn(v, "spatial")) errors.push("$:unexpected_spatial");
    if (Object.hasOwn(v, "annotations") && (v.format !== "f32le" || !v.sampling ||
        v.annotations.some((m,i) => m.offset_ms >= v.sampling.duration_ms ||
          (i && m.offset_ms < v.annotations[i-1].offset_ms)))) errors.push("$:marker_window");
  }
  if (v.format !== "u16le-cine" && Object.hasOwn(v, "cine")) errors.push("$:unexpected_cine");
  return errors;
}
function semantics(kind, v) {
  const errors = [];
  if (kind === "InputDefinition" && v.min > v.max) errors.push("$:range_order");
  if (kind === "ReferenceInterval" && v.low > v.high) errors.push("$:range_order");
  if (kind === "Observation" || kind === "PublicObservation") {
    if ((v.status === "available") !== (v.value !== null)) errors.push("$:status_value");
    if (v.observed_at_ms > v.acquired_at_ms) errors.push("$:observation_time");
    if (v.released_at_ms !== null && v.released_at_ms < v.acquired_at_ms) errors.push("$:release_time");
    if (v.reference_interval && (v.reference_interval.low > v.reference_interval.high || v.reference_interval.unit !== v.unit))
      errors.push("$:reference_interval");
  }
  if (kind === "CapabilityManifest") {
    if (!unique(v.inputs, "code") || !unique(v.outputs, "code")) errors.push("$:duplicate_code");
    if (v.inputs.some(x => x.min > x.max)) errors.push("$:range_order");
  }
  if (kind === "PatientProfile" && !unique(v.initial_parameters, "code")) errors.push("$:duplicate_code");
  if (kind === "EncounterState") {
    if (!unique(v.checkpoints, "provider_id")) errors.push("$:duplicate_provider");
    if (v.checkpoints.some(c => c.source_time_ms > v.time_ms)) errors.push("$:future_checkpoint");
    if (v.checkpoints.some(c => c.encounter_id !== v.encounter_id || c.profile_id !== v.profile_id ||
      c.profile_version !== v.profile_version || c.seed !== v.seed || c.source_revision > v.revision))
      errors.push("$:checkpoint_binding");
  }
  if (kind === "Checkpoint" && v.reference !== "cp-" + v.sha256) errors.push("$:checkpoint_reference");
  if (kind === "ArtifactManifest" || kind === "PublicArtifact") errors.push(...artifactExtensions(v));
  if (kind === "ArtifactManifest") {
    if (!["u16le-volume", "u16le-cine"].includes(v.format) && !v.sampling) errors.push("$:waveform_metadata");
    if (!unique(v.channels, "code")) errors.push("$:duplicate_channel");
    if ((v.visibility === "released" && v.released_at_ms === null)
      || (v.visibility === "private" && v.released_at_ms !== null)
      || (v.released_at_ms !== null && v.released_at_ms < v.acquired_at_ms)) errors.push("$:release_time");
    if (v.format === "f32le" && (v.shape.length !== 2 || v.shape[1] !== v.channels.length
      || v.shape.reduce((a, b) => a * b, 1) * 4 !== v.byte_length || !v.sampling)) errors.push("$:array_layout");
    else if (v.format === "f32le" && (Math.abs(v.shape[0] - v.sampling.duration_ms * v.sampling.sample_rate_hz / 1000) > 0.000001
      || v.sampling.start_ms + v.sampling.duration_ms > v.acquired_at_ms)) errors.push("$:sampling_window");
    if (v.format === "f32le" && v.channels.some(c => c.scale === 0)) errors.push("$:calibration");
  }
  if (kind === "PublicArtifact") {
    if (!unique(v.channels, "code")) errors.push("$:duplicate_channel");
    if (v.format === "f32le" && (v.shape.length !== 2 || v.shape[1] !== v.channels.length))
      errors.push("$:array_layout");
    const metadata = ["sampling", "byte_length", "sha256"].filter(k => Object.hasOwn(v, k));
    if (!["u16le-volume", "u16le-cine"].includes(v.format) && metadata.length && metadata.length !== 3) errors.push("$:waveform_metadata");
    if (v.format === "f32le" && metadata.length !== 3) errors.push("$:waveform_metadata");
    if (v.format === "f32le" && v.channels.some(c => c.scale === 0)) errors.push("$:calibration");
    if (v.format === "f32le" && metadata.length === 3 && v.shape.length === 2 &&
      (v.shape[0] * v.shape[1] * 4 !== v.byte_length ||
      Math.abs(v.shape[0] - v.sampling.duration_ms * v.sampling.sample_rate_hz / 1000) > 0.000001))
      errors.push("$:array_layout");
  }
  if (kind === "Configuration" && (!unique(v.owners, "code") || !unique(v.providers, "provider_id")))
    errors.push("$:duplicate_owner_or_provider");
  if (kind === "InvestigationDefinition") {
    const keys = v.requirements.map(r => JSON.stringify([r.provider_id, r.code]));
    if (new Set(keys).size !== keys.length) errors.push("$:duplicate_requirement");
  }
  if (kind === "ProviderResult") {
    if (v.status !== "available" && (v.observations.length || v.artifact_ids.length || v.checkpoint)) errors.push("$:partial_failure");
    if (!unique(v.observations, "observation_id")) errors.push("$:duplicate_id");
    for (const obs of v.observations) {
      if (obs.encounter_id !== v.encounter_id || obs.source_revision !== v.source_revision ||
        obs.acquisition_id !== v.acquisition_id || obs.acquired_at_ms !== v.source_time_ms)
        errors.push("$:binding");
      if (obs.released_at_ms !== null) errors.push("$:provider_cannot_release");
    }
    if (v.checkpoint && (v.checkpoint.provider_id !== v.provider_id || v.checkpoint.provider_version !== v.provider_version
      || v.checkpoint.source_time_ms > v.source_time_ms || v.checkpoint.encounter_id !== v.encounter_id
      || v.checkpoint.source_revision !== v.source_revision)) errors.push("$:checkpoint_binding");
  }
  if (kind === "PublicProjection") {
    if (!unique(v.observations, "observation_id") || !unique(v.artifacts, "artifact_id")) errors.push("$:duplicate_id");
    if (v.orders.some(order => order.ordered_at_ms > v.time_ms)) errors.push("$:future_order");
    const orderIds = v.orders.filter(order => Object.hasOwn(order, "order_id")).map(order => order.order_id);
    if (new Set(orderIds).size !== orderIds.length) errors.push("$:duplicate_order");
    for (const obs of v.observations) {
      if (obs.released_at_ms === null || obs.released_at_ms > v.time_ms) errors.push("$:unreleased");
    }
    for (const artifact of v.artifacts)
      if (artifact.format === "f32le" && artifact.sampling &&
          artifact.sampling.start_ms + artifact.sampling.duration_ms > v.time_ms) errors.push("$:future_waveform");
  }
  return errors;
}

function semanticTree(node, value, path, errors) {
  if (node.$ref) {
    const kind = node.$ref.slice(8);
    for (const e of semantics(kind, value)) errors.push(path + e.slice(1));
    return semanticTree(defs[kind], value, path, errors);
  }
  if (Array.isArray(value) && node.items)
    value.forEach((v, i) => semanticTree(node.items, v, path + "[" + i + "]", errors));
  else if (typeMatches(value, "object"))
    for (const [key, child] of Object.entries(node.properties || {}))
      if (Object.hasOwn(value, key)) semanticTree(child, value[key], path + "." + key, errors);
}

export function validate(kind, value) {
  if (!Object.hasOwn(defs, kind)) return ["$:unknown_contract"];
  const errors = [];
  check(defs[kind], value, "$", errors);
  if (!errors.length) semanticTree({$ref: "#/$defs/" + kind}, value, "$", errors);
  return errors;
}
export function requireValid(kind, value) {
  const errors = validate(kind, value);
  if (errors.length) throw Error(kind + ": " + errors.join(", "));
  return value;
}

function tag(v) {
  if (v === null) return ["z"];
  if (typeof v === "boolean") return ["b", v];
  if (typeof v === "number") {
    if (!Number.isFinite(v) || Math.abs(v) > maxSafe) throw Error("nonportable number");
    const buf = new ArrayBuffer(8);
    new DataView(buf).setFloat64(0, v === 0 ? 0 : v, false);
    const hex = Array.from(new Uint8Array(buf), x => x.toString(16).padStart(2, "0")).join("");
    return ["n", hex];
  }
  if (typeof v === "string") {
    if (!v.isWellFormed()) throw Error("nonportable string");
    return ["s", v];
  }
  if (Array.isArray(v)) return ["a", v.map(tag)];
  if (typeMatches(v, "object")) {
    const keys = Object.keys(v).sort();
    if (keys.some(k => !k.isWellFormed())) throw Error("nonportable key");
    return ["o", keys.map(k => [k, tag(v[k])])];
  }
  throw Error("nonportable value");
}
export function canonicalText(value) { return JSON.stringify(tag(value)); }

// Web Crypto keeps canonical hashes portable to browsers.
async function canonicalDigest(data) {
  const digest = await globalThis.crypto.subtle.digest("SHA-256", new TextEncoder().encode(canonicalText(data)));
  return Array.from(new Uint8Array(digest), b => b.toString(16).padStart(2, "0")).join("");
}
export async function acquisitionId(fields) {
  const {acquisition_id: ignored, ...data} = fields;
  requireValid("AcquisitionRequest", {...data, acquisition_id:"pending"});
  return "acq-" + await canonicalDigest(data);
}
export async function waveformArtifactId(manifest) {
  const fields = ["encounter_id", "acquisition_id", "source_revision", "modality", "format", "byte_length",
    "sha256", "shape", "channels", "sampling", "acquired_at_ms", "provenance_id"];
  const bound = Object.fromEntries(fields.filter(key => Object.hasOwn(manifest, key)).map(key => [key, manifest[key]]));
  for (const key of ["spatial", "cine", "annotations"]) if (Object.hasOwn(manifest, key)) bound[key] = manifest[key];
  return "art-" + await canonicalDigest(bound);
}

export async function validateProviderResult(result, request, manifest, definition, artifacts) {
  requireValid("AcquisitionRequest", request);
  requireValid("CapabilityManifest", manifest);
  requireValid("InvestigationDefinition", definition);
  requireValid("ProviderResult", result);
  if (request.acquisition_id !== await acquisitionId(request) ||
      request.provider_id !== manifest.provider_id || request.provider_version !== manifest.provider_version ||
      request.investigation_id !== definition.investigation_id || request.investigation_version !== definition.version)
    throw Error("acquisition binding mismatch");
  for (const k of ["acquisition_id","encounter_id","source_revision","source_time_ms","provider_id","provider_version"])
    if (result[k] !== request[k]) throw Error("provider result binding mismatch: " + k);
  if (result.status !== "available") {
    if (artifacts && Object.keys(artifacts).length) throw Error("failed result has artifacts");
    return result;
  }
  const expected = new Map(definition.requirements.filter(r => r.provider_id === request.provider_id).map(r => [r.code,r.unit]));
  const outputs = new Map(manifest.outputs.map(o => [o.code,o.unit]));
  if (!expected.size || [...expected].some(([code,unit]) => outputs.get(code) !== unit)) throw Error("unavailable output");
  const actual = new Map();
  if (definition.result_schema === "Observation") {
    if (result.artifact_ids.length) throw Error("unexpected artifact");
    for (const o of result.observations) {
      if (o.code.system !== "local" || actual.has(o.code.code)) throw Error("duplicate or nonlocal observation");
      actual.set(o.code.code,o.unit);
    }
  } else {
    if (result.observations.length || !artifacts || Object.keys(artifacts).length !== result.artifact_ids.length ||
        result.artifact_ids.some(id => !Object.hasOwn(artifacts,id))) throw Error("artifact manifests required");
    let sampleCount = 0;
    for (const [id,a] of Object.entries(artifacts)) {
      requireValid("ArtifactManifest",a);
      if (["f32le", "u16le-volume", "u16le-cine"].includes(a.format)) {
        if (id !== await waveformArtifactId(a)) throw Error("artifact identity mismatch");
        sampleCount += a.shape.reduce((x, y) => x * y, 1);
        if (sampleCount > manifest.resource_limits.max_samples) throw Error("waveform sample limit exceeded");
      }
      if (a.artifact_id !== id || a.visibility !== "private" || a.released_at_ms !== null ||
          ["acquisition_id","encounter_id","source_revision"].some(k => a[k] !== request[k]) ||
          a.acquired_at_ms !== request.source_time_ms) throw Error("artifact binding mismatch");
      for (const c of a.channels) {
        if (actual.has(c.code)) throw Error("duplicate artifact channel");
        actual.set(c.code,c.unit);
      }
    }
  }
  if (actual.size !== expected.size || [...expected].some(([k,u]) => actual.get(k) !== u)) throw Error("output mismatch");
  if (result.checkpoint && (["profile_id","profile_version","seed"].some(k => result.checkpoint[k] !== request[k]) ||
      result.checkpoint.kind !== manifest.restore)) throw Error("checkpoint binding mismatch");
  return result;
}
