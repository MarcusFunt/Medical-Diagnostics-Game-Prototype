import test from "node:test";
import assert from "node:assert/strict";
import { formatTime, previewPoints } from "./view-model.mjs";

test("time formatting rejects missing or invalid values", () => {
  assert.equal(formatTime(1250), "1.3 s");
  assert.equal(formatTime(undefined), "Unavailable");
  assert.equal(formatTime(-1), "Unavailable");
});
test("sample previews are bounded and reject nonfinite data", () => {
  assert.equal(previewPoints({ samples: [0, Infinity] }), null);
  assert.equal(previewPoints({ samples: Array(10001).fill(0) }), null);
  assert.equal(previewPoints({ samples: [0, 1] }), "8.0,112.0 592.0,8.0");
  assert.equal(previewPoints({ display_waveform: { leads: { II: [1, 1] } } }), "8.0,112.0 592.0,112.0");
});
