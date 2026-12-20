import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";
import { validate, canonicalText, acquisitionId, validateProviderResult } from "../contracts/validate-v1.mjs";

const read = name => JSON.parse(readFileSync(new URL("../fixtures/engineering/" + name, import.meta.url), "utf8"));
for (const c of read("contract-cases-v1.json")) {
  test(c.name, () => assert.equal(validate(c.kind, c.value).length === 0, c.valid));
}
test("nonfinite and nonportable numbers are rejected", () => {
  const value = read("contract-cases-v1.json")[8].value;
  for (const n of [NaN, Infinity, -Infinity, true, 2**60])
    assert.ok(validate("Observation", { ...value, value: n }).length);
  assert.ok(validate("UnknownContract", {}).length);
});
test("canonical vectors match Python", () => {
  for (const c of read("canonical-vectors-v1.json")) {
    const digest = createHash("sha256").update(canonicalText(c.value), "utf8").digest("hex");
    assert.equal(digest, c.sha256);
  }
});
test("acquisition identity and provider binding match the Python fixture", async () => {
  const {request,result,manifest,definition} = read("acquisition-binding-v1.json");
  assert.equal(await acquisitionId(request), request.acquisition_id);
  assert.deepEqual(await validateProviderResult(result, request, manifest, definition), result);
  for (const [key,value] of Object.entries({acquisition_id:"other",encounter_id:"other",
    source_revision:4,source_time_ms:1201,provider_id:"other",provider_version:"other"})) {
    await assert.rejects(validateProviderResult({...result,[key]:value},request,manifest,definition));
  }
  const wrongUnit=structuredClone(result);
  wrongUnit.observations[0].unit="mm[Hg]";
  await assert.rejects(validateProviderResult(wrongUnit,request,manifest,definition));
  const wrongRequest={...request,seed:8};
  await assert.rejects(validateProviderResult(result,wrongRequest,manifest,definition));
  const wrongCheckpoint=structuredClone(result);
  wrongCheckpoint.checkpoint={...read("contract-cases-v1.json")[12].value.checkpoint,
    provider_id:request.provider_id,provider_version:request.provider_version,
    encounter_id:request.encounter_id,source_revision:request.source_revision,
    profile_id:request.profile_id,profile_version:request.profile_version,seed:8,source_time_ms:request.source_time_ms};
  await assert.rejects(validateProviderResult(wrongCheckpoint,request,manifest,definition));
});
test("waveform public contracts and order-bound acquisition match Python", async () => {
  const {cases, request} = read("waveform-contract-v1.json");
  for (const c of cases) assert.equal(validate(c.kind, c.value).length === 0, c.valid);
  assert.equal(await acquisitionId(request), request.acquisition_id);
  assert.notEqual(await acquisitionId({...request, order_id:"order-2"}), request.acquisition_id);
});
test("failed provider results cannot carry artifact manifests", async () => {
  const {request, result, manifest, definition} = read("acquisition-binding-v1.json");
  const failed = {...result, status:"unavailable", observations:[], artifact_ids:[]};
  delete failed.checkpoint;
  await assert.rejects(validateProviderResult(failed, request, manifest, definition, {unexpected:{}}));
});
test("waveform result binds calibration to the artifact identity", async () => {
  const {request, result, manifest, definition} = read("acquisition-binding-v1.json");
  const artifact = read("waveform-contract-v1.json").identity_vector;
  const waveform = {...result, observations:[], artifact_ids:[artifact.artifact_id]};
  const investigation = {...definition, result_schema:"ArtifactManifest"};
  const artifacts = {[artifact.artifact_id]:artifact};
  await validateProviderResult(waveform, request, manifest, investigation, artifacts);
  const limited = {...manifest, resource_limits:{...manifest.resource_limits, max_samples:1}};
  await assert.rejects(validateProviderResult(waveform, request, limited, investigation, artifacts));
  artifact.channels[0].scale = 2;
  await assert.rejects(validateProviderResult(waveform, request, manifest, investigation, artifacts));
});
test("volume geometry and signal markers bind to portable artifact identities", async () => {
  for (const {request,result,manifest,definition,artifacts} of read("multimodal-contract-v1.json")) {
    await validateProviderResult(result, request, manifest, definition, artifacts);
    const id = Object.keys(artifacts)[0], artifact = artifacts[id];
    const changed = structuredClone(artifact);
    if (changed.spatial) changed.spatial.spacing_mm[0] += 1;
    else changed.annotations[0].label += " changed";
    await assert.rejects(() => validateProviderResult(result, request, manifest, definition, { [id]: changed }));
    const tooSmall = { ...manifest, resource_limits: { ...manifest.resource_limits, max_samples: 1 } };
    await assert.rejects(() => validateProviderResult(result, request, tooSmall, definition, artifacts));
    if (artifact.spatial) {
      const bad = structuredClone(artifact); bad.spatial.spacing_mm[0] = 0;
      assert.ok(validate("ArtifactManifest", bad).length);
    } else {
      const bad = structuredClone(artifact); bad.annotations[0].offset_ms = bad.sampling.duration_ms;
      assert.ok(validate("ArtifactManifest", bad).length);
    }
  }
});

test("cine geometry, timing and bytes bind to the portable artifact identity", async () => {
  const { request, result, manifest, definition, artifacts } = read("cine-contract-v1.json");
  await validateProviderResult(result, request, manifest, definition, artifacts);
  const id = Object.keys(artifacts)[0], artifact = artifacts[id];
  const changed = structuredClone(artifact);
  changed.cine.pixel_spacing_mm[0] = 2;
  await assert.rejects(() => validateProviderResult(result, request, manifest, definition, { [id]: changed }));
  for (const field of ["start_ms", "frame_interval_ms"]) {
    const bad = structuredClone(artifact); bad.cine[field]++;
    assert.ok(validate("ArtifactManifest", bad).length);
  }
  const bad = structuredClone(artifact); delete bad.cine;
  assert.ok(validate("ArtifactManifest", bad).length);
});
