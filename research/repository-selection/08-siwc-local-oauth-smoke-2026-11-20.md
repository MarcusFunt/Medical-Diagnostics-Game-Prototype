# SIWC local OAuth smoke integration — Medical Diagnostics Game

**Date:** 20 November 2026 (Europe/Copenhagen)  
**Status:** The initial retry completed SIWC OAuth with `gpt-6.2-sol`. After the user specified GPT-6 Luna as the required model, the verifier was pinned to `gpt-6-luna`; two authorization attempts timed out, and the third **completed Luna model discovery and one inference request**. The refresh token was revoked successfully.  
**Purpose:** Resolve the SIWC prerequisite separately from candidate repository T0/T1. This is a bounded feasibility check for the locally run, personal, noncommercial game, not a production authentication implementation or general eligibility guarantee.

## Documented eligibility and constraints

The OpenAI-authored SIWC cookbook says ChatGPT plan usage is available to personal projects that run locally. The quickstart also says plan usage is available to open-source partners and selected private clients. These category statements make the local personal use case plausible; only a successful authorization and model request can establish that the current account/workspace is eligible. Identity sign-in alone is not plan-use consent.

The local OAuth flow uses PKCE and a loopback callback, requests explicit `chatgpt.tokens.use.direct` and `resource.invoke` scopes, validates the returned ID token, discovers the account’s models, and uses the OAuth bearer token at the public Responses API. The request uses `store: false` and `stream: true`, and it is successful only after `response.completed`. No standard API key, API-key billing fallback, Codex credential, or ChatGPT backend endpoint is used.

Official sources reviewed:

- [OpenAI cookbook: Integrating Sign in with ChatGPT in a local app](https://developers.openai.com/cookbook/articles/sign-in-with-chatgpt)
- [SIWC quickstart](https://developers.openai.com/siwc/quickstart)
- [Registration and sign-in](https://developers.openai.com/siwc/token-sharing-open-source/sign-in)
- [Models and inference](https://developers.openai.com/siwc/token-sharing-open-source/models-and-inference)
- [Accounts, sessions, refresh and revocation](https://developers.openai.com/siwc/token-sharing-open-source/profiles-and-sessions)
- [Current preview limitations](https://developers.openai.com/siwc/token-sharing-open-source/preview-limitations)

## Minimal local client

The implementation is in [`siwc-smoke.mjs`](../../experiments/playable-slice/siwc-smoke.mjs), with built-in Node tests in [`siwc-smoke.test.mjs`](../../experiments/playable-slice/siwc-smoke.test.mjs). It uses Node built-ins only and needs no package installation.

The smoke client:

1. Creates a stable, opaque host ID and saves it with an issued client ID under `%LOCALAPPDATA%\MedicalDiagnosticsGame\siwc-smoke.json`. The file contains no access, refresh, or ID token.
2. Starts an HTTP callback bound only to `127.0.0.1` at `/auth/callback`; generates fresh PKCE, state, and nonce values; and opens the system browser for the account holder to sign in and review scopes.
3. Checks returned state/client binding, exchanges the code, validates the ID-token signature, issuer, audience, expiry, nonce, and subject, and checks the granted inference scopes.
4. Requests the account’s listable model catalog and sends one nonclinical text prompt to `/v1/responses` with `store: false`, `stream: true`; requires `response.completed`.
5. Revokes the refresh token before exit and clears token values from the process object. It writes no token or identity values to the workspace or logs.

The browser prompt is a user action. The script does not submit sign-in, password, MFA, or consent controls.

## Verification log

| Check | Result |
|---|---|
| Node runtime | `v24.15.0` |
| Unit checks | `node --test research/siwc-smoke/siwc-smoke.test.mjs` — 4 passed, 0 failed. Tests cover the RFC 7636 PKCE vector, GPT-6 Luna model pin, signed ID-token claims, split SSE frames, and response completion/failure handling. |
| Local callback/OIDC metadata | Initial attempt timed out; the Sol authorization passed loopback/OIDC checks. Two Luna attempts timed out; the third Luna callback passed state, client, ID-token signature, issuer, audience, expiry, nonce, and subject checks. |
| Granted inference scopes | Luna authorization included `chatgpt.tokens.use.direct`, `resource.invoke`, `openid`, and `offline_access`. |
| Account-specific model discovery | Sol run returned 12 entries and selected `gpt-6.2-sol`; Luna run returned 12 entries and selected the required listable slug `gpt-6-luna`. |
| OAuth Responses request / `response.completed` | One fixed prompt was sent to GPT-6 Luna with `store: false` and `stream: true`; `response.completed` received. The earlier Sol run also completed. |
| Refresh-token revocation | Confirmed successful for both completed authorization runs. |
| API-key fallback | None implemented |

The only inference input was the fixed string `Reply with exactly: SIWC smoke test passed.` No clinical case, patient data, reference text, or game content was sent. The verifier requires `gpt-6-luna` and does not fall back to another model. The first two Luna authorization attempts timed out; the third completed model discovery, inference, and refresh-token revocation.

## Scope and limitations

This smoke client does not persist tokens, implement a full account picker, store/reuse ID-token identity, test refresh after restart, or exercise revoked access, usage exhaustion, cancellation recovery, and all model/feature limits. It deliberately revokes its short-lived refresh session after one successful request. Therefore a passing result will prove only that this local install can complete one current consent and inference path; it will not certify account eligibility for other users, long-term token management, production security, terms compliance, or support for voice/image-generation features.

If consent is declined, the requested plan-use scope is absent, or the account/workspace blocks access, record a blocker and stop. Do not substitute conventional API-key billing or another user’s token.
