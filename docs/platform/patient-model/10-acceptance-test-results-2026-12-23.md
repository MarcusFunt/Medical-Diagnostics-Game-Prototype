# Shared patient acceptance tests

The checks ran on Marcus_Computer against the working tree at
`c4b60664517113ad066a70ec84eb241c4cd7533e`, including the existing uncommitted
shared-patient changes. Each encounter used a temporary SQLite database.
The cases, laboratory values and injected model responses are fictional.

## Results

| Test | Result | Evidence |
| --- | --- | --- |
| 1. Two providers claim one variable | Pass | A second provider claiming heart rate is rejected during configuration validation. |
| 2. Required provider input missing | Gap | Removing heart rate rejects the entire configuration. A structured unavailable capability is returned for an omitted provider in a valid configuration, but not for this missing-input case. |
| 3. Two units describe one quantity | Pass | The CBC rejects an unexpected haemoglobin unit. The Pulse adapter converts 15,000 mg/dL to 15 g/dL in its conversion function. |
| 4. Patient advances after collection | Pass | The later heart rate changes while the captured CBC and its released evidence remain unchanged. |
| 5. Existing result opened twice | Pass | Reopening the authority returns the same evidence and revision. |
| 6. Independent samples | Pass within model scope | Separate orders have distinct acquisition IDs and times. Both match the authored CBC values, which are constant in this model. |
| 7. Unknown patient fact | Pass | An unrecognized question returns an explicit uncertain answer. |
| 8. AI invents a finding | Pass through production gateway | The JavaScript normalizer rejects a response containing an extra assertion. Gate A blocks it without changing evidence or revision. |
| 9. Restore encounter | Pass | Reopening the database preserves the accepted patient snapshot, projection, revision and released evidence. |
| 10. Model version changes | Partial | Unknown versions are rejected and a modified saved encounter is blocked. There is no migration or stored compatibility decision in this test. |
| 11. Two diseases affect one variable | Pass within model scope | The authored heart-rate rule is checked for all four combinations of infection and iron deficiency, plus a later time. |
| 12. Evidence is insufficient | Pass within model scope | No evidence or CBC alone leaves iron deficiency unsupported. Label accuracy is reported separately from evidence support and the cause remains unestablished. |

## Additional boundary check

Bypassing the JavaScript normalizer and directly returning a successful topic
with an extra invented answer causes Gate A to commit an authored answer
instead of rejecting the whole response. The invented text is never included
in patient evidence. Add strict response-key validation at the authority
boundary if rejection is required even for a faulty adapter.

## Reproduction

Run from the repository root.

```text
python -B -m unittest discover -s experiments/gate-a -p test_patient_acceptance.py -v
```

The focused suite ran 15 tests, with 13 normal passes and two expected failures.
The expected failures record the missing-input status and strict authority
response rejection described above. They should become ordinary passing tests
when those behaviors are implemented. The gateway check requires Node.js and
is skipped when Node.js is unavailable.

These checks do not run a live AI model, native Pulse physiology, or clinical
validation. The clinical model is a bounded authored teaching model. It has no
CBC measurement noise or general disease-interaction engine.

## Broader regression suites

The Gate A suite ran 191 tests with 26 skipped and two expected failures.
The platform suite ran 26 tests successfully. Both commands exited with code 0.
The skipped tests were not counted as passes.

```text
python -B -m unittest discover -s experiments/gate-a -p "test_*.py" -q
python -B -m unittest discover -s platform_tests -p "test_*.py" -q
```
