/** Text inference adapters for the local model lab and grounded game dialogue. */
import { readSseEvents } from "./siwc-smoke.mjs";

export const DEFAULT_SELECTION = Object.freeze({ providerId: "siwc", modelId: "gpt-6-luna" });
const MODEL_ID = /^[A-Za-z0-9][A-Za-z0-9._:/-]{0,199}$/;
const PROVIDERS = Object.freeze({
  siwc: { label: "Sign in with ChatGPT", description: "Uses the authorized ChatGPT plan" },
  openai: { label: "OpenAI API key", description: "Uses OPENAI_API_KEY and API billing" },
  ollama: { label: "Ollama", description: "Local Ollama server" },
  fixture: { label: "Offline fixtures", description: "Deterministic software tests only" },
});
const FIXTURES = ["fixture-echo-v1", "fixture-uppercase-v1"];
const OPENAI = "https://api.openai.com/v1";
const MAX_TEXT = 32000;

export class ModelError extends Error {
  constructor(code) { super(code); this.code = code; }
}
const fail = code => { throw new ModelError(code); };
const safeCode = value => typeof value === "string" && /^[A-Za-z0-9_.-]{1,80}$/.test(value) ? value : null;
export function validateTarget(target) {
  if (!target || typeof target !== "object" || !Object.hasOwn(PROVIDERS, target.providerId))
    fail("unknown_provider");
  if (typeof target.modelId !== "string" || !MODEL_ID.test(target.modelId)) fail("invalid_model_id");
  if (target.providerId === "fixture" && !FIXTURES.includes(target.modelId)) fail("unknown_fixture");
  return { providerId: target.providerId, modelId: target.modelId };
}
function ollamaOrigin(value) {
  let url;
  try { url = new URL(value || "http://127.0.0.1:11434"); } catch { fail("invalid_ollama_url"); }
  if (url.protocol !== "http:" || !["127.0.0.1", "[::1]", "localhost"].includes(url.hostname) ||
      url.username || url.password || url.pathname !== "/" || url.search || url.hash)
    fail("invalid_ollama_url");
  return url.origin;
}
async function json(response, label) {
  if (!response.ok) {
    let body;
    try { body = await response.json(); } catch { /* An admission error can be non-JSON. */ }
    const code = safeCode(body?.error?.code);
    fail(code ? label + "_" + code + "_" + response.status : label + "_http_" + response.status);
  }
  try { return await response.json(); } catch { fail(label + "_invalid_json"); }
}
function checkPrompt(input, instructions) {
  if (typeof input !== "string" || !input.trim() || input.length > 12000) fail("invalid_input");
  if (typeof instructions !== "string" || instructions.length > 4000) fail("invalid_instructions");
}
function completedText(response) {
  return Array.isArray(response?.output) ? response.output.flatMap(item => item.content || [])
    .filter(part => part.type === "output_text").map(part => part.text || "").join("") : "";
}

/**
 * getSiwcToken must refresh an authorized session in the host process.
 * The runtime never returns credentials and never switches billing providers.
 */
export function createModelRuntime({ getSiwcToken, isSiwcConnected, env = process.env,
  fetchImpl = globalThis.fetch, now = Date.now } = {}) {
  let selected = validateTarget({
    providerId: env.GAME_LLM_PROVIDER || DEFAULT_SELECTION.providerId,
    modelId: env.GAME_LLM_MODEL || (env.GAME_LLM_PROVIDER && env.GAME_LLM_PROVIDER !== "siwc"
      ? fail("model_id_required_for_provider") : DEFAULT_SELECTION.modelId),
  });
  let siwcCatalog = null;
  async function request(url, options = {}) {
    try { return await fetchImpl(url, { ...options, redirect: "error", signal: AbortSignal.timeout(90000) }); }
    catch { fail("provider_network_error"); }
  }
  async function token(providerId) {
    if (providerId === "siwc") {
      if (!isSiwcConnected?.() || !getSiwcToken) fail("luna_auth_required");
      return getSiwcToken();
    }
    if (providerId === "openai") {
      if (!env.OPENAI_API_KEY) fail("openai_api_key_required");
      return env.OPENAI_API_KEY;
    }
    fail("provider_has_no_token");
  }
  function status() {
    return {
      selection: { ...selected }, defaultSelection: { ...DEFAULT_SELECTION },
      providers: Object.entries(PROVIDERS).map(([id, meta]) => ({
        id, ...meta, configured: id === "siwc" ? !!isSiwcConnected?.()
          : id === "openai" ? !!env.OPENAI_API_KEY : true,
        ...(id === "fixture" ? { testOnly: true } : {}),
      })),
    };
  }
  async function listModels(providerId) {
    if (!Object.hasOwn(PROVIDERS, providerId)) fail("unknown_provider");
    if (providerId === "fixture") return FIXTURES.map(id => ({ id }));
    if (providerId === "ollama") {
      const body = await json(await request(ollamaOrigin(env.GAME_OLLAMA_URL) + "/api/tags"), "ollama_models");
      return (Array.isArray(body.models) ? body.models : []).map(m => m.name || m.model)
        .filter(id => typeof id === "string" && MODEL_ID.test(id)).slice(0, 300).map(id => ({ id }));
    }
    const access = await token(providerId);
    const body = await json(await request(OPENAI + "/models", {
      headers: { Authorization: "Bearer " + access, Accept: "application/json" },
    }), "openai_models");
    const rows = providerId === "siwc"
      ? (Array.isArray(body.models) ? body.models.filter(m => m.visibility === "list")
        .map(m => ({ id: m.slug, label: m.display_name })) : [])
      : (Array.isArray(body.data) ? body.data.map(m => ({ id: m.id })) : []);
    const models = [];
    for (const row of rows) {
      if (typeof row.id !== "string" || !MODEL_ID.test(row.id) || models.some(m => m.id === row.id)) continue;
      models.push({ id: row.id, ...(typeof row.label === "string" && row.label.length <= 120 ? { label: row.label } : {}) });
      if (models.length === 500) break;
    }
    const ids = models.map(m => m.id);
    if (providerId === "siwc") siwcCatalog = { access, ids, at: now() };
    return models;
  }
  async function openAIText(target, input, instructions, maxOutputTokens, effort) {
    const access = await token(target.providerId);
    if (target.providerId === "siwc") {
      if (!siwcCatalog || siwcCatalog.access !== access || now() - siwcCatalog.at > 60000)
        await listModels("siwc");
      if (!siwcCatalog?.ids.includes(target.modelId)) fail("model_not_available");
    }
    const body = { model: target.modelId, input: [{ role: "user", content: input }],
      ...(instructions ? { instructions } : {}),
      ...(target.providerId === "openai" ? { max_output_tokens: maxOutputTokens } : {}),
      ...(effort ? { reasoning: { effort } } : {}), store: false, stream: true };
    const response = await request(OPENAI + "/responses", {
      method: "POST", headers: { Authorization: "Bearer " + access,
        "Content-Type": "application/json", Accept: "text/event-stream" },
      body: JSON.stringify(body),
    });
    if (!response.ok) { await json(response, "inference"); fail("inference_failed"); }
    let text = "", completed = false, usage = null;
    try {
      for await (const event of readSseEvents(response.body)) {
        if (event.type === "response.failed") {
          const code = safeCode(event.response?.error?.code);
          fail(code ? "inference_" + code : "inference_failed");
        }
        if (event.type === "error" || event.type === "response.incomplete" ||
            event.type === "response.refusal.delta") fail("inference_failed");
        if (event.type === "response.output_text.delta") text += event.delta || "";
        if (text.length > MAX_TEXT) fail("output_too_long");
        if (event.type === "response.completed") {
          completed = true;
          if (!text) text = completedText(event.response);
          const u = event.response?.usage;
          if (Number.isFinite(u?.input_tokens) && Number.isFinite(u?.output_tokens))
            usage = { inputTokens: u.input_tokens, outputTokens: u.output_tokens };
        }
      }
    } catch (error) {
      if (error instanceof ModelError) throw error;
      fail("inference_stream_error");
    }
    if (!completed || !text.trim() || text.length > MAX_TEXT) fail("incomplete_response");
    return { text, usage };
  }
  async function runText({ target = selected, input, instructions = "", maxOutputTokens, effort } = {}) {
    target = validateTarget(target);
    checkPrompt(input, instructions);
    if (target.providerId === "siwc" && maxOutputTokens != null) fail("unsupported_output_limit");
    maxOutputTokens ??= 2048;
    if (!Number.isInteger(maxOutputTokens) || maxOutputTokens < 1 || maxOutputTokens > 8192)
      fail("invalid_output_limit");
    if (effort != null && (!["low", "medium", "high"].includes(effort) ||
        !["siwc", "openai"].includes(target.providerId))) fail("unsupported_reasoning_effort");
    const start = now();
    let result;
    if (target.providerId === "fixture") {
      // The game receives an explicit unknown topic. Lab prompts use deterministic text transforms.
      const text = instructions.startsWith("Identify every distinct patient-history topic")
        ? '{"topic_ids":["unknown"]}' : instructions.startsWith("Classify the patient interview question")
        ? '{"topic_id":"unknown"}' : instructions.startsWith("You are a fictional patient")
          ? '{"text":"I\'m not sure about that.","fact_refs":[],"subjective_report":true,"uncertainty":true}'
          : target.modelId === "fixture-uppercase-v1" ? input.toUpperCase() : input;
      result = { text: text.slice(0, MAX_TEXT), usage: null };
    } else if (target.providerId === "ollama") {
      const data = await json(await request(ollamaOrigin(env.GAME_OLLAMA_URL) + "/api/chat", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ model: target.modelId, stream: false,
          messages: [...(instructions ? [{ role: "system", content: instructions }] : []),
            { role: "user", content: input }], options: { num_predict: maxOutputTokens } }),
      }), "ollama_inference");
      if (typeof data.message?.content !== "string" || !data.message.content.trim() ||
          data.message.content.length > MAX_TEXT || data.done !== true) fail("incomplete_response");
      result = { text: data.message.content, usage: Number.isFinite(data.prompt_eval_count) &&
        Number.isFinite(data.eval_count) ? { inputTokens: data.prompt_eval_count, outputTokens: data.eval_count } : null };
    } else {
      result = await openAIText(target, input, instructions, maxOutputTokens, effort);
    }
    return { ...target, ...result, latencyMs: Math.max(0, now() - start) };
  }
  return {
    status, listModels, runText,
    selection: () => ({ ...selected }),
    select: target => { selected = validateTarget(target); return { ...selected }; },
  };
}
