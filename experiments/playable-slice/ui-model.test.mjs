import assert from "node:assert/strict";
import test from "node:test";
import { resetSessionScopedDrafts } from "./ui-model.mjs";

function form(defaultValue, value) {
  return {
    value,
    reset() { this.value = defaultValue; },
  };
}

test("changing encounters resets unsubmitted diagnosis and interview drafts", () => {
  const diagnosis = form("", "DX-A");
  const reasoning = form("", "prior encounter note");
  const question = form("", "prior encounter question");

  assert.equal(resetSessionScopedDrafts("play-one", "play-two", [diagnosis, reasoning, question]), true);
  assert.equal(diagnosis.value, "");
  assert.equal(reasoning.value, "");
  assert.equal(question.value, "");
});

test("refreshing the same encounter preserves its unsubmitted drafts", () => {
  const diagnosis = form("", "DX-A");
  const reasoning = form("", "draft for this encounter");

  assert.equal(resetSessionScopedDrafts("play-one", "play-one", [diagnosis, reasoning]), false);
  assert.equal(diagnosis.value, "DX-A");
  assert.equal(reasoning.value, "draft for this encounter");
});
