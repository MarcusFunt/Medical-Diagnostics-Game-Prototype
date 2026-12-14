# SIWC eligibility assessment — Medical Diagnostics Game

**Date:** 20 November 2026
**Status:** **Documented category fit: YES, conditionally. Live account/app authorization: NOT TESTED.**
**Scope:** Locally run, personal, private, noncommercial, never-sold, diagnosis-only educational application using an eligible ChatGPT Plus or Pro account for its own interactive functions; **no conventional separately billed API-key usage**. This is not a medical service for actual patient care.

## 1. Bottom-line determination

The September 28, 2026 **OpenAI-authored cookbook** explicitly states that ChatGPT plan usage is available to **“open-source projects, personal projects that run locally, and selected private apps”**. It also states the flow is for **“open-source tools and personal projects that run locally”** and says paid or **remotely hosted** apps must seek access. The official overview calls the documentation applicable to **“open-source and locally hosted apps”**. Therefore, as currently specified, this is a plausible **documented personal-local-project use case**. **Publishing the source is not established as a prerequisite for this narrowly defined local/personal path** merely because other quickstart wording refers to open-source partners and selected private clients.

This is **not** a certification or claim that OpenAI has approved an actual app or the user's account. OpenAI's quickstart also uses the narrower phrase **“all open-source partners and selected private clients”**, so documentation is not perfectly uniform. The decisive confirmation remains an **authorized OAuth registration and successful model call** for the real locally installed application. If refused, record an integration blocker; do **not** silently switch to API-key billing, scrape ChatGPT, reuse Codex credentials, or share another user's OAuth token.

## 2. Official supporting sources (retrieved/reviewed 20 November 2026)

| Source | Direct relevant statement / impact |
|---|---|
| https://developers.openai.com/cookbook/articles/sign-in-with-chatgpt | OpenAI-authored 28 Sep 2026 cookbook: personal projects that run locally eligible category; Plus/Pro plan flow without API key; separate sign-in + permission. |
| https://developers.openai.com/siwc/quickstart | Public quickstart: eligible Plus/Pro users, open-source partners and selected private clients; issuance/authorization and separate Responses permission. Wording qualifies certainty for private clients. |
| https://developers.openai.com/siwc/token-sharing-open-source | Overview: ChatGPT plan usage for open-source and **locally hosted** apps; `ext_agent_host_id`, dynamic client registration, user/workspace-bound credentials. |
| https://developers.openai.com/siwc/token-sharing-open-source/sign-in | OAuth Code + PKCE, ID token verification, user-approved scopes; local callback and account consent. |
| https://developers.openai.com/siwc/token-sharing-open-source/models-and-inference | Discover available models and use OAuth token with Responses API; model set not guaranteed per plan. |
| https://developers.openai.com/siwc/token-sharing-open-source/profiles-and-sessions | Expiration, refresh, revocation, account-specific limits and session isolation. |
| https://developers.openai.com/siwc/token-sharing-open-source/preview-limitations | Current supported transport, request fields, tool and input limits; see below. |
| https://openai.com/policies/sign-in-with-chatgpt-terms/ | SIWC-specific terms; credentials only from authorized supported sign-in flow, ongoing terms/usage rules. |

**Evidence type:** OpenAI-authored public documentation and policy text, not a credentialed runtime test, OpenAI support determination, legal opinion or account-specific permission.

## 3. Eligibility conditions mapped to this project

| Criterion | Project status | Assessment |
|---|---|---|
| Personal project run on own computer | Confirmed first-version deployment | **Fits explicitly documented local-personal category.** |
| Never sold / no paid remote hosting | Confirmed | Compatible with cookbook route, but noncommercial status alone is not the basis of eligibility. |
| Source code publicly open-source | Not confirmed; private educational use | **Not required by cookbook's alternative personal-local wording**, but quickstart/preview language is not fully uniform. Do not assume public hosted access. |
| Plus/Pro subscriber | Target product requirement, live account entitlement not examined | Appropriate target; actual model and usage access determined at OAuth sign-in. |
| User consent for plan sharing | Not obtained | Mandatory before model requests; successful identity-only sign-in is insufficient. |
| Local app handles OAuth securely | Not implemented | Need PKCE, loopback callback, persistent host ID, ID-token validation, token refresh/revocation and local protected storage. |
| Standard API-key charges | Explicitly forbidden | Use **OAuth** access token for allowed Responses API; don't configure regular billed project API key or hidden fallback. |
| Image creation, speech, hosted retrieval | No assumed runtime support | Check preview limitations before promising modalities; medical image generation/asset prep is a **separate component**, not assured by SIWC. |
| Real patient use | Explicitly excluded | Keep fictional or rights-cleared permitted resources; no patient-specific clinical decision claims. |

## 4. Integration constraints — exact consequences

1. **Transport is still the Responses API** (`https://api.openai.com/v1`) with an OAuth access token and granted `chatgpt.tokens.use.direct`/`resource.invoke` scope. **No API key or separate API billing** is required for *eligible* requests; SIWC is not a free, offline or unlimited alternative inference provider.
2. OAuth dynamic registration uses a stable device `ext_agent_host_id`, registered `client_id`, system-browser consent and **PKCE**, with access/refresh tokens managed in the local privileged application process, never exposed to the renderer/browser web page.
3. The current SIWC Responses preview expects `store: false` and `stream: true`, and complete request input context. HTTP continuation using `previous_response_id` is not supported; client should manage its own bounded conversation state.
4. Preview tools do **not** include hosted image generation, hosted file search, Code Interpreter, native computer use or hosted MCP/connectors. Supported text/image/file inputs depend on available model; audio/video and transcription APIs are not currently supported in this flow. **Do not promise automatic MRI/CT synthesis or voice via SIWC.**
5. Backend **background mode** is not accepted. Patient-generation requests can be started as foreground user interactions; bulk unattended generation may require a separate product policy/engineering decision and must not bypass account/usage limits.
6. Model availability, usage allowance, shared plan limits, workspace restrictions and expiration must be discovered at run time. When access fails/exhausts, expose an actionable error; don't silently use API-key billing or accept unverified clinical model output.
7. Only the signed-in user's authorized AI work may consume that user's plan. Do not pool credentials across case-library users or distribute a copy of tokens with a saved/generated case.
8. Fictional patient data, study metadata and reference text sent to inference endpoints are **network transmissions** even if the UI and local database reside on the user's computer. Do not transmit real patient records, restricted reference texts or copyrighted assets without the relevant rights and privacy review.

## 5. Unperformed decisive confirmation — next stage

**No OAuth login, test model request, credential inspection or app implementation was performed during this desk assessment.** Once the user separately authorizes a tiny credentialed feasibility spike:

1. Implement/adapt the documented local SIWC development-kit flow, using a persistent host ID and a loopback callback on `127.0.0.1`.
2. Have the actual player select their ChatGPT account, authorize `chatgpt.tokens.use.direct` and verify exact granted scopes; no app should act on stored account credentials without that explicit flow.
3. Discover the models exposed to that profile and send one tiny `store:false`, `stream:true` request via OAuth, then confirm completed response and no standard API key.
4. Exercise expired token, revoked access, five-hour/plan allowance exhaustion, cancellation and failure; ensure no unauthorized or billed fallback.
5. Record client SDK/release, selected workspace/plan class (not sensitive token strings), request status and error category; redact credentials and never persist secrets in research logs.

**Result:** *Category-eligible in principle* (official cookbook supports personal local projects); *not yet proven operationally eligible* without the live consent and authorization result.
