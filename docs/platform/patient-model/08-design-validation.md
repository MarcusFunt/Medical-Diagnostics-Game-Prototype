# Stage 1 design validation

## Result

The shared patient specification and bounded adult example are complete as a design packet. The catalog has 30 entries and five proposed owners. Its dependencies resolve without cycles. The only catalog unit absent from the current v1 unit enumeration is `ug/L`. A compatible representation remains an implementation decision.

The existing clinical-case regression suite passed seven tests at commit `c4b60664517113ad066a70ec84eb241c4cd7533e` on 23 December 2026. Those tests cover the existing fictional cases, including evidence cutoff, timing and recovery, seeded consistency, public boundaries and optional model output handling.

The existing Gate A suite passed 39 tests and the provider-dispatch suite passed 14. All local links in this packet resolve. The catalog self-tests passed on the project machine.

## Repeat the checks

Run these commands from the repository root.

```text
python -B docs/platform/patient-model/check_catalog.py --self-test
python -B -m unittest discover -s experiments/gate-a -p test_clinical_cases.py -v
python -B -m unittest discover -s experiments/gate-a -p test_gate_a.py -q
python -B -m unittest discover -s experiments/gate-a -p test_provider_dispatch.py -q
```

The catalog checker tests the proposed catalog structure and compares units with the checked-in v1 schema. Its eight self-tests exercise a valid catalog and rejection of duplicate IDs, unknown owners, missing inputs, dependency cycles, unknown units, missing meanings and empty category vocabularies. A unit accepted as a proposed design extension still requires runtime compatibility work.

## Evidence status

| Area | Stage 1 result | Remaining work |
| --- | --- | --- |
| Catalog structure | Checked | Review entries as the scope grows. |
| Ownership | Proposed owner per entry | Test actual provider ownership and semantic mappings in a selected configuration. |
| Timing and recovery | Existing clinical regression suite passed | Verify new providers against equal-time, interrupted-write and recovery cases. |
| Cross-model consistency | Specified | Establish method-specific tolerances and run coupled tests. |
| Uncertainty and disclosure | Specified | Implement and test negative, unknown, unavailable and pending states, multi-topic answers and failed inference. |
| Clinical plausibility | Source review only | Validate supported populations, interactions and numerical mappings. |
| Educational validity | Rubric boundary specified | Review evidence sufficiency, alternatives and scoring with appropriate cases and reviewers. |

No new patient engine, provider binding or clinical case was activated by these checks. Existing tests are engineering evidence for the existing behavior. They do not establish clinical or educational validity for the proposed model.
