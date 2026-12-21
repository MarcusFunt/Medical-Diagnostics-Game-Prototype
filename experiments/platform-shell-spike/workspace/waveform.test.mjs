import test from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { decodeWaveform, channelSeries } from "./waveform.mjs";

function fixture() {
  const bytes = Buffer.alloc(24);
  [1, 10, 2, 20, 3, 30].forEach((value, i) => bytes.writeFloatLE(value, i * 4));
  return { encoding: "f32le-base64", data_base64: bytes.toString("base64"), manifest: {
    artifact_id: "art-1", format: "f32le", shape: [3, 2], byte_length: 24,
    sha256: createHash("sha256").update(bytes).digest("hex"),
    sampling: { sample_rate_hz: 2, start_ms: 1000, duration_ms: 1500 },
    channels: [{ code: "a", label: "A", unit: "mV", scale: 2, offset: 1 },
               { code: "b", label: "B", unit: "mV", scale: -1, offset: 0 }],
  } };
}

test("decoding preserves channel calibration and sample times", async () => {
  const wave = await decodeWaveform(fixture());
  assert.deepEqual(channelSeries(wave, 0).points, [
    { time_ms: 1000, value: 3 }, { time_ms: 1500, value: 5 }, { time_ms: 2000, value: 7 },
  ]);
  assert.deepEqual(channelSeries(wave, 1, { startMs: 1500, endMs: 2500 }).points, [
    { time_ms: 1500, value: -20 }, { time_ms: 2000, value: -30 },
  ]);
});

test("corrupt bytes, invalid dimensions, and invalid calibration are rejected", async () => {
  const corrupt = fixture(); corrupt.data_base64 = Buffer.alloc(24).toString("base64");
  await assert.rejects(() => decodeWaveform(corrupt));
  const dimensions = fixture(); dimensions.manifest.shape = [4, 2];
  await assert.rejects(() => decodeWaveform(dimensions));
  const calibration = fixture(); calibration.manifest.channels[0].scale = 0;
  await assert.rejects(() => decodeWaveform(calibration));
});

test("cursor measurements use original calibrated frames and enforce bounds", async () => {
  const { sampleAt, sampleWindow, measureSamples } = await import("./waveform.mjs");
  const wave = await decodeWaveform(fixture());
  assert.deepEqual(sampleAt(wave, 1, 2), { time_ms: 2000, value: -30 });
  assert.deepEqual(sampleWindow(wave, 1250, 2000), { first: 1, last: 1 });
  assert.equal(sampleWindow(wave, 2100, 2500), null);
  assert.deepEqual(measureSamples(wave, 1, 0, 2), {
    from: { time_ms: 1000, value: -10 }, to: { time_ms: 2000, value: -30 },
    deltaMs: 1000, deltaValue: -20,
  });
  assert.throws(() => sampleAt(wave, 0, 3));
  assert.throws(() => sampleAt(wave, 2, 0));
  assert.throws(() => sampleWindow(wave, NaN, 2000));
});

test("window statistics use every original sample", async () => {
  const { sampleStatistics } = await import("./waveform.mjs");
  const wave = await decodeWaveform(fixture());
  assert.deepEqual(sampleStatistics(wave, 0, 1000, 2500), { min: 3, max: 7, mean: 5, peakFrame: 2 });
  assert.equal(sampleStatistics(wave, 0, 2100, 2500), null);
});
