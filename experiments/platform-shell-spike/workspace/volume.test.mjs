import test from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { decodeVolume, volumeSlice, pixelDistance } from "./volume.mjs";

function fixture() {
  const data = Buffer.alloc(24);
  for (let i = 0; i < 12; i++) data.writeUInt16LE(i * 100, i * 2);
  return { encoding: "u16le-base64", data_base64: data.toString("base64"), manifest: {
    artifact_id: "art-1", modality: "image", format: "u16le-volume", shape: [2, 2, 3], byte_length: 24,
    sha256: createHash("sha256").update(data).digest("hex"),
    channels: [{ code: "volume-intensity", label: "Relative intensity", unit: "1", scale: 1, offset: 0 }],
    spatial: { axis_order: "slice,row,column", spacing_mm: [2, 3, 4] },
  } };
}

test("volume decoding preserves slice order, windowing and physical distance", async () => {
  const volume = await decodeVolume(fixture());
  assert.equal(volume.view.getUint16(12, true), 600);
  assert.deepEqual([...volumeSlice(volume, 1, 200, 600).slice(0, 4)], [128, 128, 128, 255]);
  assert.equal(pixelDistance(volume, { row: 0, column: 0 }, { row: 1, column: 1 }), 5);
  assert.throws(() => volumeSlice(volume, 2, 10, 5));
  assert.throws(() => pixelDistance(volume, { row: 2, column: 0 }, { row: 0, column: 0 }));
});
test("volume rejects corrupt bytes, invalid geometry and oversized shapes", async () => {
  for (const change of [
    p => { p.data_base64 = Buffer.alloc(24).toString("base64"); },
    p => { p.manifest.spatial.spacing_mm[1] = 0; },
    p => { p.manifest.shape = [256, 256, 256]; },
    p => { p.manifest.spatial.axis_order = "column,row,slice"; },
  ]) {
    const packet = fixture(); change(packet); await assert.rejects(() => decodeVolume(packet));
  }
});

test("image window defaults can use the actual intensity range", async () => {
  const { volumeRange } = await import("./volume.mjs");
  const volume = await decodeVolume(fixture());
  assert.deepEqual(volumeRange(volume), { min: 0, max: 1100 });
});
