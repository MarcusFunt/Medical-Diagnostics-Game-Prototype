import test from "node:test";
import assert from "node:assert/strict";
import { createModelRuntime, DEFAULT_SELECTION, validateTarget } from "./model-runtime.mjs";

const sse = events => new Response(events.map(event => "data: " + JSON.stringify(event) + "\n\n").join(""),
  { headers: { "Content-Type": "text/event-stream" } });
const completed = text => sse([
  { type: "response.output_text.delta", delta: text },
  { type: "response.completed", response: { usage: { input_tokens: 4, output_tokens: 2 } } },
]);

test("defaults to SIWC and Luna and never falls back when disconnected", async () => {
  let calls = 0;
  const runtime = createModelRuntime({ env: {}, isSiwcConnected: () => false,
    fetchImpl: async () => { calls++; throw Error("unexpected"); } });
  assert.deepEqual(runtime.selection(), DEFAULT_SELECTION);
  assert.equal(runtime.status().providers.find(p => p.id === "siwc").configured, false);
  await assert.rejects(() => runtime.runText({ input: "hello" }), /luna_auth_required/);
  assert.equal(calls, 0);
});

test("fixtures and explicit selection require no credentials", async () => {
  const runtime = createModelRuntime({ env: {} });
  assert.deepEqual((await runtime.listModels("fixture")).map(m => m.id),
    ["fixture-echo-v1", "fixture-uppercase-v1"]);
  runtime.select({ providerId: "fixture", modelId: "fixture-uppercase-v1" });
  assert.equal((await runtime.runText({ input: "hello" })).text, "HELLO");
  assert.equal((await runtime.runText({ input: "question",
    instructions: "Classify the patient interview question into a topic." })).text, '{"topic_id":"unknown"}');
  assert.throws(() => runtime.select({ providerId: "fixture", modelId: "unknown" }), /unknown_fixture/);
  assert.deepEqual(runtime.selection(), { providerId: "fixture", modelId: "fixture-uppercase-v1" });
});

test("SIWC uses the authorized account catalog and completed Responses stream", async () => {
  const calls = [];
  const runtime = createModelRuntime({ env: {}, isSiwcConnected: () => true, getSiwcToken: async () => "test-token",
    fetchImpl: async (url, options) => {
      calls.push({ url, options });
      if (url.endsWith("/models")) return Response.json({ models: [
        { slug: "gpt-6-luna", visibility: "list" }, { slug: "hidden", visibility: "hidden" }] });
      return completed("answer");
    } });
  assert.deepEqual(await runtime.listModels("siwc"), [{ id: "gpt-6-luna" }]);
  const result = await runtime.runText({ input: "hello", instructions: "brief" });
  assert.equal(result.text, "answer");
  assert.deepEqual(result.usage, { inputTokens: 4, outputTokens: 2 });
  assert.equal(calls.length, 2);
  assert.equal(calls[1].options.headers.Authorization, "Bearer test-token");
  const body = JSON.parse(calls[1].options.body);
  assert.equal(body.model, "gpt-6-luna");
  assert.equal(body.store, false);
  assert.equal(body.stream, true);
  assert.equal(Object.hasOwn(body, "max_output_tokens"), false);
  await assert.rejects(() => runtime.runText({ input: "hello", maxOutputTokens: 100 }), /unsupported_output_limit/);
  assert.equal(calls[1].options.redirect, "error");
  await assert.rejects(() => runtime.runText({ target: { providerId: "siwc", modelId: "hidden" },
    input: "hello" }), /model_not_available/);
  assert.equal(calls.length, 2);
});

test("API-key and Ollama adapters use their own endpoints and never share tokens", async () => {
  const calls = [];
  const runtime = createModelRuntime({ env: { OPENAI_API_KEY: "test-key", GAME_OLLAMA_URL: "http://127.0.0.1:12345" },
    fetchImpl: async (url, options) => {
      calls.push({ url, options });
      if (url.endsWith("/models")) return Response.json({ data: [{ id: "gpt-6-luna" }] });
      if (url.endsWith("/responses")) return completed("cloud");
      if (url.endsWith("/api/tags")) return Response.json({ models: [{ name: "local:latest" }] });
      return Response.json({ message: { content: "local" }, done: true, prompt_eval_count: 2, eval_count: 1 });
    } });
  assert.deepEqual(await runtime.listModels("openai"), [{ id: "gpt-6-luna" }]);
  assert.equal((await runtime.runText({ target: { providerId: "openai", modelId: "gpt-6-luna" }, input: "hi" })).text, "cloud");
  assert.deepEqual(await runtime.listModels("ollama"), [{ id: "local:latest" }]);
  assert.equal((await runtime.runText({ target: { providerId: "ollama", modelId: "local:latest" }, input: "hi" })).text, "local");
  assert.equal(calls[1].options.headers.Authorization, "Bearer test-key");
  assert.equal(calls[3].options.headers.Authorization, undefined);
  assert.equal(calls[3].url, "http://127.0.0.1:12345/api/chat");
  assert.equal(JSON.parse(calls[3].options.body).stream, false);
});

test("rejects unsafe configuration, invalid prompts, and unsupported options", async () => {
  assert.throws(() => validateTarget({ providerId: "__proto__", modelId: "x" }), /unknown_provider/);
  assert.throws(() => validateTarget({ providerId: "openai", modelId: "x y" }), /invalid_model_id/);
  assert.throws(() => createModelRuntime({ env: { GAME_LLM_PROVIDER: "ollama" } }), /model_id_required/);
  const runtime = createModelRuntime({ env: { GAME_OLLAMA_URL: "http://example.com:11434" } });
  await assert.rejects(() => runtime.listModels("ollama"), /invalid_ollama_url/);
  await assert.rejects(() => runtime.runText({ input: "" }), /invalid_input/);
  await assert.rejects(() => runtime.runText({ target: { providerId: "fixture", modelId: "fixture-echo-v1" },
    input: "x", effort: "high" }), /unsupported_reasoning_effort/);
});

test("incomplete and failed streams never become successful output", async () => {
  const target = { providerId: "openai", modelId: "gpt-6-luna" };
  for (const [events, expected] of [
    [[{ type: "response.output_text.delta", delta: "partial" }], /incomplete_response/],
    [[{ type: "response.failed", response: { error: { code: "subscription_sharing_usage_limit_exceeded" } } }],
      /inference_subscription_sharing_usage_limit_exceeded/],
    [[{ type: "response.incomplete" }], /inference_failed/],
  ]) {
    const runtime = createModelRuntime({ env: { OPENAI_API_KEY: "test" }, fetchImpl: async () => sse(events) });
    await assert.rejects(() => runtime.runText({ target, input: "hello" }), expected);
  }
});
