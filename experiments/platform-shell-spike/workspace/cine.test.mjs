import test from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { decodeCine, cineFrame, cineDistance } from "./cine.mjs";

function fixture() {
  const data = Buffer.alloc(24);
  for (let i = 0; i < 12; i++) data.writeUInt16LE(i * 100, i * 2);
  return { encoding: "u16le-cine-base64", data_base64: data.toString("base64"), manifest: {
    artifact_id: "art-1", modality: "echo", format: "u16le-cine", shape: [3, 2, 2], byte_length: 24,
    acquired_at_ms: 200, sha256: createHash("sha256").update(data).digest("hex"),
    channels: [{ code: "echo-intensity", label: "Relative echo intensity", unit: "1", scale: 1, offset: 0 }],
    cine: { axis_order: "frame,row,column", pixel_spacing_mm: [3, 4], start_ms: 0, frame_interval_ms: 100 },
  } };
}

test("cine preserves frame timing, windowing and spatial calibration", async () => {
  const cine = await decodeCine(fixture());
  assert.equal(cine.view.getUint16(8, true), 400);
  assert.deepEqual([...cineFrame(cine, 1, 200, 400).slice(0, 4)], [128, 128, 128, 255]);
  assert.equal(cineDistance(cine, { row: 0, column: 0 }, { row: 1, column: 1 }), 5);
  assert.throws(() => cineFrame(cine, 3, 200, 400));
  assert.throws(() => cineDistance(cine, { row: 2, column: 0 }, { row: 0, column: 0 }));
});

test("cine rejects corrupted data, wrong timing, geometry and oversized shapes", async () => {
  for (const change of [
    p => { p.data_base64 = Buffer.alloc(24).toString("base64"); },
    p => { p.manifest.cine.start_ms = 1; },
    p => { p.manifest.cine.pixel_spacing_mm[0] = 0; },
    p => { p.manifest.cine.axis_order = "slice,row,column"; },
    p => { p.manifest.shape = [256, 256, 256]; },
    p => { p.manifest.channels[0].scale = 2; },
  ]) {
    const packet = fixture(); change(packet); await assert.rejects(() => decodeCine(packet));
  }
});
