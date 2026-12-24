# Mixed-case practice version 1 (verification candidate)

The new **Start mixed-case practice** action samples among the five verified
varied families (v5 anaemia, v6 metabolic, v7 mixed chronic/acute, v8 respiratory,
v9 acid-base). It does not replace any focused generation route, alter the
older case payloads, or change the clinical model and its grading.

- Seed comes from the existing recoverable start request. Family selection
  uses a separate hash domain (`mixed-practice/1:family` semantics) rather
  than the modulo-three phenotype pattern. The selected family and seed
  still construct the identical underlying focused clinical model.
- A separate deterministic generic practice case identity and version marker
  distinguish a mixed practice case from the focused variant. Generation
  explicitly accepts the practice version, rejects unknown versions and
  conflicts with a focused model request, and the authority regenerates the
  same case during saved-state validation. The generic practice identifier
  does not encode the selected family in plain text.
- The active catalog, public presentation and UI announce “Mixed clinical
  practice,” not the underlying model version. The actual model version is
  disclosed after submission for learning and reproducibility. Clinical
  capture internals, source hashes and acquisition methods remain pinned
  to the underlying model.
- The learner gets the union of supported diagnosis labels. An out-of-family
  choice is a legitimate differential but cannot borrow support from
  another diagnosis. Graders handle the union safely; older focused catalogs
  remain unchanged and continue to reject out-of-catalog choices.
- This is not a fully blind or anti-cheat system: chief complaint and patient
  findings are intended clues, actual investigation availability and capture
  methods remain model-specific and can hint at the family. The UI explicitly
  says so. Unsupported data remain unavailable rather than being disguised by
  fabricated normal results. Open-source local code is not an adversarial
  secret. No clinical model coefficients or real data are added.

## Synthetic distribution

1,000 deterministic seeds; unique family count and the three internal latent
seed patterns. This checks coverage and independence, not prevalence or an
adaptive selection policy.

| Underlying family | Count | Seed mod 3 = 0 / 1 / 2 |
|---|---:|---:|
| Varied anaemia v5 | 222 | 74 / 72 / 76 |
| Metabolic v6 | 192 | 62 / 63 / 67 |
| Mixed system v7 | 205 | 63 / 77 / 65 |
| Respiratory v8 | 183 | 80 / 54 / 49 |
| Acid-base v9 | 198 | 55 / 67 / 76 |

Three focused Gate A tests passed (red-first before implementation), including
500 seeds, same underlying focused model but separate practice identity,
per-family wrong label without borrowed support, generic active projection,
closed-encounter model disclosure, restore, idempotency, conflicting and
unknown practice markers. Focused client 17, player backend 9, production
build passed and route replay conflict check passed. The entire native and
browser regression is running as durable verifier 008; this is a candidate
until verified. See OVERNIGHT-DEVELOPMENT.md.

### Mixed practice verification complete (03:01 CET)

Verifier 008 completed at 03:01:21 CET. Native Gate A: 303 tests run, 2 optional skips, zero failures; generated contracts passed. Platform Python 34, JS 58; player Python 24, JS 42; workspace 69; production build and actual Chromium clinical-browser workflow all passed, including mixed practice, union catalog, submission and reload. The branch retains all earlier focused model contracts; case family is withheld until feedback, but available investigations may hint at the family. No actual medical or clinical validation. Next: standalone deterministic measurement uncertainty, then consider integration under a separate versioned practice contract.
