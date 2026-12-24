# Christmas evening development handover (24 December 2026)

## Scope and status

This handover describes the separate overnight development branch, not the normal running game or main. It is an educational fictional diagnosis/reasoning simulator, not a medical device or validated medical guidance. Existing patient mechanisms, reference interpretations and rubrics remain authored and need independent clinical review. No real patient records, account credentials, new clinical calibration or live model inference were introduced. The local authorized public MIMIC-IV demonstration source was read-only; all source numerical aggregates remained local and no individual patient rows were published.

## Verified evening milestones

| Commit | Outcome |
|---|---|
| `cf37b82` | Same-specimen CBC and chemistry source audit with explicit missingness and subject grouping. |
| `aa897b9` | Unit-explicit source-to-fictional comparison candidates behind a human review gate; none were automatically approved. |
| `7f8e8c2` | Strict same-admission serial source observations, with suppression for small cohorts. |
| `bb2ed5e` | Fictional ideal trajectory versus observed sample variation; six-hour authored boundary. |
| `29cf025` | Player-facing exact current sample comparisons and time-boundary explanation. |
| `ef5282f` | Completed-case timeline, immutable cutoff and local study exports including sample changes. |
| `fef85d1` | Patient-directed symptom and own exposure history separated from other people's symptoms. |
| `28456dd` | Bounded visible case-library lists, complete search, older session identity/recovery. |
| `97be7d6` | Targeted seven-family metabolic/endocrine/nutrition practice using existing authored models. |
| `03ea105` | Shared availability and state-field coverage audits, plus held-out rubric stress. |

These are ten evening milestone commits encompassing 69 changed files, 2,661 inserted and 49 deleted lines relative to the previous verified afternoon handover `3e469f9`. The combined afternoon/evening work before this record contains 27 commits and 156 changed files relative to the afternoon starting revision `44f0c548`. Main remains `851e36e32ea9921993736f6bea23d9dc0e363250`. The running application was not deployed or modified.

## Experimental evidence and limitations

- 96 distinct demonstration source subjects with strict CBC panels and separately 96 for chemistry; serial same-admission eligibility was smaller at 73 and 68. These hospital observations are not an untreated trajectory or matched clinical validation of the game's fictional cases. Source-to-fictional mapping candidates remain review-blocked. [Paired](PAIRED-LAB-AUDIT.md), [serial](SERIAL-LAB-AUDIT.md), [mapping](REFERENCE-MAPPING-DRAFTS.md).
- The 29-version historical trajectory audit tested 2,900 version/seed combinations across three intervals (8,700 encounter-interval evaluations, not 8,700 independent cases). In 6–12 hours all 50,440 ideal values remained unchanged while 16,657 displayed measurements differed. The UI and completed review preserve exact collection time and explain this authored limit. [Trajectory](FICTIONAL-TRAJECTORY-AUDIT.md), [comparison](SAMPLE-COMPARISON.md), [study review](STUDY-REVIEW.md).
- The targeted seven-family protocol had two independent fictional rubric samples: 100 and 500 encounters, 3,538 and 17,736 alternative diagnosis choices respectively; no tested invariant findings. This is a software/rubric consistency result, not clinical sensitivity or specificity. In the 500-case sample 239 reference selections were fully supported, 101 partially and 160 insufficiently supported by available authored evidence; 72 sole deferrals were appropriate. In particular, some adrenal, thyroid and nutritional reference causes need deliberate uncertainty; do not make unsupported specificity a requirement. [Targeted practice](OVERLAP-PRACTICE.md).
- The exact status-only audit of 164 fictional encounters and 4,708 full-menu requests showed that identical opening menus do not remove later capability clues. 70 of 82 held-out synthetic status vectors uniquely matched an authored family with exhaustive probing. No unsupported request mutated the encounter. The typed field inventory also identified a small number of basic-representation leads (renal function and ferritin); no unmodeled CBC or chemistry specification variant was fully represented across the sample. Do not solve this by manufacturing a normal lab result or enabling an unreviewed assay. [Availability](AVAILABILITY-AUDIT.md), [state fields](SHARED-FIELD-AUDIT.md).

## Recommended next work

1. Review the scoped renal-function and ferritin representations against the existing authored mechanisms, measurement definitions and independent clinical sources before adding any new versioned capability. This is an engineering lead, not permission to expose the panel automatically.
2. Develop genuinely shared CBC/chemistry inputs across relevant existing disease mechanisms with consistent specimen/time/unit semantics. Explicitly model missingness rather than fill with normal/default answers. Then repeat blind availability and evidence-bound grading checks.
3. Run a real manual, fictional blind playtest using the targeted overlap format: one initial clue, requested findings only, no answer key, and a final defensible diagnosis or uncertainty decision. Review cases in which the reference is not fully supported and improve independently reviewed evidence requirements. The current targeted practice is not a new neurological or psychiatric disease model.
4. Independent scientific review, clinical reference mapping approval, target-device/manual accessibility review, clean-machine native reconstruction and separately authorized live-model testing remain release gates. Do not use the game for real clinical decisions or claim validated clinical performance. Main/live deployment requires a separate decision.

## Final exact verification

Engineering revision `03ea10518f8015166d067f1b58bb4f8fb9d5ff87` passed both exact GitHub workflows: [Engineering regression](https://github.com/MarcusFunt/Medical-Diagnostics-Game-Prototype/actions/runs/51665852570) and [Platform contracts and shell spike](https://github.com/MarcusFunt/Medical-Diagnostics-Game-Prototype/actions/runs/51665852541). All final evening engineering milestone workflows were green on their exact revisions.

A fresh detached checkout of the exact engineering revision on Marcus Computer, with a pinned `npm ci` (26 packages), passed the production build, 154 workspace JavaScript tests, 840 generated public projections including 280 completed/restored study export checks, and all 18 Chromium suites at 22:19:16 CET. The independently repeated native game test from that same detached checkout passed at 22:25:41 CET: 545 Gate A tests (two optional skips), 51 platform Python tests, 58 platform JavaScript tests, 44 player Python tests and 45 player JavaScript tests. The original workspace remains on main with the original HEAD; both exact development and detached verification worktrees were clean. This is a fresh source checkout with the existing installed native dependencies, not a clean-machine native rebuild. Logs remain in the isolated local evidence directories. No live deployment was made.

The handover document and its index are documentation-only. They do not alter any of the tested runtime, source mechanisms, test implementation, dependencies or case data. A manual fictional preview is the appropriate next gate; this is not approval for clinical or production use.
