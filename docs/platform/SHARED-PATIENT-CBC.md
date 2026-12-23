# Shared patient and full blood count

## Scope

New fictional clinical encounters use the versioned `shared-patient/1` snapshot. Gate A owns clinical time, revision, order lifecycle and persistence. The snapshot contains the pinned authored model, profile, private conditions, typed values and patient reports. Values carry their units and owner. The snapshot is bound to the encounter, case version, time and revision and has a canonical checksum.

The bounded adult model retains the existing teaching trajectories. Its values are authored approximations. The oxygen saturation field is a simplified display, and the ferritin and CRP values retain the original fixture behavior. No calibrated Pulse-to-clinical mapping or new disease interaction is implied.

Examinations, current vitals, interview responses and clinical reports read the shared state. The optional dialogue model may select a topic. It receives no private patient state or diagnosis. The case supplies the authorized response.

## Full blood count

1. Select a clinical case in the React workspace and order **Full blood count**.
2. Gate A captures the shared patient at five simulated minutes after the order.
3. The authored CBC adapter reads haemoglobin, mean cell volume and white cell count with their declared units. This teaching panel covers those three measurements. It binds the result to the encounter, order, source time, source revision and patient snapshot checksum.
4. The result remains private until its scheduled release at 15 simulated minutes. The evidence card then shows the sample ID and method.
5. Cite the released evidence in the diagnosis submission. The existing rubric evaluates its role alongside other cited findings.

The captured result is immutable. Reopening it or restoring the game returns the same result. A new order produces a new sample ID. Submission closes pending orders. Recovery checks the snapshot, sample, capture event and released evidence bindings.

## Compatibility and limits

Existing saved clinical encounters without a shared snapshot retain the legacy path. New encounters use the shared snapshot even for previously generated cases. The native Pulse and engineering provider workflows remain separate and unchanged.

The full blood count is the first investigation with the new acquisition binding. Other clinical investigations read the shared authored values and retain their existing release and evidence format. Further provider mappings, clinical calibration, differential validation and multi-condition interactions remain open.

## Verification

Run from the repository root.

```text
python -B -m unittest discover -s experiments/gate-a -p test_shared_patient.py -v
python -B -m unittest discover -s experiments/gate-a -p test_clinical_cases.py -v
```

The shared-patient tests cover state and patient-report consistency, collection and release boundaries, persistence, repeated orders, submission cutoff, legacy compatibility, invalid inputs and corrupted recovery.
