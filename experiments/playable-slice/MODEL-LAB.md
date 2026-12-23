# Model lab

The local model lab compares text responses and selects the model used for new
game interview requests. The default is Sign in with ChatGPT (SIWC) with
`gpt-6-luna`.

## Run

Start the game with `./game.ps1 -Command start` from the repository root.
Open [the model lab](http://127.0.0.1:8787/models/) on the same computer. The
player and clinical workspace also link to it. Use the port supplied to
`game.ps1` if it differs from 8787.

1. Sign in with ChatGPT and approve ChatGPT plan usage. The account must be
   eligible and the selected model must appear in its model catalog.
2. Choose a provider and list its available models, or enter a model ID.
3. Add up to four models and run the same fictional prompt and optional
   instructions. Results show elapsed time and token counts when supplied.
4. Choose **Use for game** to change the model for subsequent interview
   requests. Restarting the server restores the startup configuration.

Clinical interviews use the model only when **Use connected model to interpret
the question** is selected. The model selects a permitted topic. The authority
still supplies the patient’s authored answer. Unavailable or invalid responses
are blocked. No model is silently substituted.

## Providers

| Provider | Configuration |
| --- | --- |
| SIWC | Sign in interactively. Tokens stay in the Node process. The model is checked against the signed-in account’s list. |
| OpenAI API | Set `OPENAI_API_KEY` in the server environment. Requests use API billing. Never put the key in the browser or repository. |
| Ollama | Run a local Ollama server with the desired model already installed. The default origin is `http://127.0.0.1:11434`. Set `GAME_OLLAMA_URL` to change the loopback origin. |
| Offline fixtures | `fixture-echo-v1` and `fixture-uppercase-v1` require no credentials. For game interviews they return the unknown topic. They are software test doubles. |

Set `GAME_LLM_PROVIDER` and `GAME_LLM_MODEL` before starting the server to
choose a different startup default. For example, in PowerShell

```powershell
$env:GAME_LLM_PROVIDER = 'fixture'
$env:GAME_LLM_MODEL = 'fixture-echo-v1'
.\game.ps1 -Command start -FixtureOnly
```

The lab sends prompts to each selected provider when **Run comparison** is
pressed. Remote requests can consume ChatGPT allowance or API credits. Use
fictional, non-identifying prompts. No prompt or result history is saved by the
lab. Provider-side handling follows the provider’s policies.

## Implementation and checks

`model-runtime.mjs` defines the common text interface, provider selection,
catalog discovery and adapters. Add a provider there to extend the lab.
`server.mjs` owns credentials and exposes local, nonce-protected operations.
The lab is a text comparison tool and does not execute agent tools.

SIWC requests use the public Responses endpoint with `store:false` and
`stream:true`. The SIWC preview does not accept `max_output_tokens`, so the
client bounds received text and request duration. OpenAI API-key requests and
Ollama requests also set their supported output-token limits. Failed or
incomplete streams never count as completed responses.

Run the offline checks from the repository root

```powershell
node --test experiments/playable-slice/model-runtime.test.mjs experiments/playable-slice/model-lab.test.mjs
```

The integration test needs Python and uses a temporary database. It exercises
the real game bridge with an offline fixture. Interactive SIWC consent and live
inference require a signed-in eligible account and are not covered by these
offline checks.

For the browser check, install the workspace dependencies and run
`node experiments/platform-shell-spike/workspace/verify-model-lab.mjs`.
Set `CHROME_PATH` if Chromium is installed outside the standard locations.

## References

- [Sign in with ChatGPT models and inference](https://developers.openai.com/siwc/token-sharing-open-source/models-and-inference)
- [SIWC preview limitations](https://developers.openai.com/siwc/token-sharing-open-source/preview-limitations)
- [GPT-6 Luna](https://developers.openai.com/api/docs/models/gpt-6-luna)
