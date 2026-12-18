import test from "node:test";
import assert from "node:assert/strict";
import { initialState, reduce, derive } from "./model.mjs";
import { validateMonitor } from "../playable-slice/monitor.mjs";

test("clinical preview has no clock or parameter mutation", () => {
  const state = initialState();
  assert.equal(reduce(state, { type: "advance", value: 1000 }), state);
  assert.equal(reduce(state, { type: "parameter", code: "heart_rate", value: 90 }), state);
  const results = reduce(state, { type: "section", value: "results" });
  assert.equal(results.section, "results");
  assert.equal(results.timeMs, 0);
});
test("sandbox validates parameters and bounds time", () => {
  const initial = initialState("sandbox");
  const changed = reduce(initial, { type: "parameter", code: "heart_rate", value: 80 });
  assert.equal(initial.values.heart_rate, 72);
  assert.equal(changed.values.heart_rate, 80);
  assert.equal(changed.revision, 1);
  const invalid = reduce(changed, { type: "parameter", code: "heart_rate", value: 900 });
  assert.equal(invalid.values.heart_rate, 80);
  assert.match(invalid.notice, /range/);
  const pressure = reduce(changed, { type: "parameter", code: "systolic_pressure", value: 60 });
  assert.equal(pressure.values.systolic_pressure, 120);
  assert.equal(pressure.revision, changed.revision);
  assert.match(pressure.notice, /exceed/);
  const run = reduce(changed, { type: "run" });
  const tick = reduce(run, { type: "tick" });
  assert.equal(tick.timeMs, 1000);
  const paused = reduce(tick, { type: "pause" });
  assert.equal(reduce(paused, { type: "tick" }), paused);
  assert.equal(reduce(paused, { type: "advance", value: 900001 }).timeMs, 1000);
  assert.deepEqual(reduce(paused, { type: "reset" }), initial);
});
test("profile changes reset the preview and do not invent missing monitor targets", () => {
  const state = reduce(initialState("sandbox"), { type: "profile", value: "engineering-respiratory" });
  assert.equal(derive(state).rows.length, 1);
  assert.equal(derive(state).projection, null);
  assert.equal(reduce(state, { type: "parameter", code: "heart_rate", value: 72 }).revision, 0);
});
test("existing PME adapter accepts the fixed complete packet", () => {
  assert.ok(validateMonitor(derive(initialState()).projection));
});
