const $ = id => document.getElementById(id);
let csrf = "", state = null, targets = [], busy = false;
const key = target => target.providerId + "/" + target.modelId;
const validId = id => /^[A-Za-z0-9][A-Za-z0-9._:/-]{0,199}$/.test(id);
const element = (tag, text, className) => {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (className) node.className = className;
  return node;
};
const notice = text => { $("notice").textContent = text; };
function working(value) {
  busy = value;
  for (const control of document.querySelectorAll("button, input, select, textarea")) control.disabled = value;
}
async function post(path, body = {}) {
  const response = await fetch(path, { method: "POST", cache: "no-store",
    headers: { "Content-Type": "application/json", "X-Local-Request": csrf }, body: JSON.stringify(body) });
  if (!response.ok) throw Error("request_http_" + response.status);
  const data = await response.json();
  if (data.status === "error") throw Error(data.error);
  return data;
}
async function refresh() {
  const response = await fetch("/api/model-lab", { cache: "no-store" });
  if (!response.ok) throw Error("settings_unavailable");
  state = await response.json();
  csrf = state.csrf;
  $("selection").textContent = key(state.selection);
  $("signin").hidden = state.auth.siwc_connected || location.hostname.endsWith(".ts.net");
  $("signout").hidden = !state.auth.siwc_connected;
  $("connections").textContent = state.providers.map(p =>
    p.label + " · " + (p.id === "ollama" ? "local service required" :
      p.configured ? "configured" : "not connected")).join(" | ");
  const previous = $("provider").value;
  $("provider").replaceChildren(...state.providers.map(p => {
    const option = element("option", p.label + (p.testOnly ? " (test only)" : ""));
    option.value = p.id;
    return option;
  }));
  $("provider").value = state.providers.some(p => p.id === previous) ? previous : state.selection.providerId;
}
function setSuggestion() {
  $("models").replaceChildren();
  const provider = $("provider").value;
  $("model").value = provider === state.selection.providerId ? state.selection.modelId :
    ["siwc", "openai"].includes(provider) ? "gpt-6-luna" :
      provider === "fixture" ? "fixture-echo-v1" : "";
}
function renderTargets() {
  $("targets").replaceChildren(...targets.map((target, index) => {
    const item = element("li");
    item.append(element("strong", key(target)));
    const use = element("button", key(target) === key(state.selection) ? "Selected for game" : "Use for game", "secondary");
    use.type = "button";
    use.disabled = key(target) === key(state.selection);
    use.addEventListener("click", () => task(async () => {
      await post("/api/model-lab/select", { target });
      await refresh();
      renderTargets();
      notice("Game model changed for this server session.");
    }));
    const remove = element("button", "Remove", "secondary");
    remove.type = "button";
    remove.addEventListener("click", () => { targets.splice(index, 1); renderTargets(); });
    item.append(use, remove);
    return item;
  }));
}
async function task(fn) {
  if (busy) return;
  working(true);
  try { await fn(); }
  catch (error) { notice("Operation blocked · " + error.message); }
  finally {
    working(false);
    // Keep the selected game model's button inactive.
    if (state) renderTargets();
  }
}
$("provider").addEventListener("change", setSuggestion);
$("list").addEventListener("click", () => task(async () => {
  notice("Listing models…");
  const { models } = await post("/api/model-lab/list", { providerId: $("provider").value });
  $("models").replaceChildren(...models.map(m => {
    const option = element("option");
    option.value = m.id;
    if (m.label) option.label = m.label;
    return option;
  }));
  if (models.length && !models.some(m => m.id === $("model").value)) $("model").value = models[0].id;
  notice(models.length ? models.length + " models available. Use the model field to choose one." : "No models returned.");
}));
$("add-form").addEventListener("submit", event => {
  event.preventDefault();
  if (!state || busy) return;
  const target = { providerId: $("provider").value, modelId: $("model").value.trim() };
  if (!validId(target.modelId)) return notice("Enter a valid model ID.");
  if (targets.length >= 4) return notice("Remove a model before adding another.");
  if (targets.some(t => key(t) === key(target))) return notice("This model is already in the comparison.");
  targets.push(target);
  renderTargets();
  notice("Model added.");
});
$("run-form").addEventListener("submit", event => {
  event.preventDefault();
  if (!targets.length) return notice("Add at least one model.");
  void task(async () => {
    $("results").replaceChildren();
    notice("Running comparison…");
    const data = await post("/api/model-lab/run", { targets, input: $("prompt").value,
      instructions: $("instructions").value });
    $("results").replaceChildren(...data.results.map(result => {
      const card = element("article", null, "result");
      card.append(element("h3", key(result)));
      card.append(element("p", result.status === "ok"
        ? result.latencyMs + " ms" + (result.usage ? " · " + result.usage.inputTokens + " input / " +
          result.usage.outputTokens + " output tokens" : "")
        : "Unavailable · " + result.error, "muted"));
      if (result.status === "ok") card.append(element("pre", result.text));
      return card;
    }));
    notice("Comparison finished.");
  });
});
$("signin").addEventListener("click", () => task(async () => {
  const { url } = await post("/api/auth/start", { return_to: "/models/" });
  const destination = new URL(url);
  if (destination.origin !== "https://auth.openai.com" || destination.pathname !== "/api/accounts/authorize")
    throw Error("invalid_authorization_url");
  location.assign(destination.href);
}));
$("signout").addEventListener("click", () => task(async () => {
  await post("/api/auth/logout");
  await refresh();
  notice("ChatGPT disconnected.");
}));
void task(async () => {
  await refresh();
  targets = [{ ...state.selection }];
  setSuggestion();
  renderTargets();
  notice(location.hostname.endsWith(".ts.net") && !state.auth.siwc_connected
    ? "For ChatGPT sign-in, open http://127.0.0.1:8787/models/ on the game host."
    : new URL(location.href).searchParams.get("signin") === "failed"
      ? "ChatGPT sign-in was not completed." : "Model lab ready.");
});
