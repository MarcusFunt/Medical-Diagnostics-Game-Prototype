# Whole-body trajectories and Pulse continuation, v23

## Scope

The v23 route adds a time-dependent lactate concentration to the v21 body and
retains the v22 calculated observations. It exposes a calculated lactate target,
response half-time and net concentration rate in the clinical workspace.
The mixed acidosis case starts with separate onset times for lactate production
and reduced ventilation. Existing pinned versions retain their original rules.

This is an educational engineering model. It has not been clinically validated.
The time constants, severity scales and response modifiers are assumptions.
The model is not suitable for treatment decisions.

## Time and quantities

The v21 graph provides the instantaneous lactate target. v23 integrates
`dL/dt = (target - L) / tau` in hours using the exact exponential solution
for each held-target segment. The nominal tau is 0.5 h and is increased by
bounded hepatic and nephron-loss drives, to at most 2 h. The half-time is
`ln(2) * tau` and the displayed net rate is in mmol/L/h. The resulting
lactate feeds the existing bicarbonate, anion-gap and acid-base rules.
These quantities are model estimates, not measured laboratory results.

Mechanism onsets split the integration grid. The grid is finer near the
observation time and the lookback is limited to 24 h. For older histories the
initial value is the local target at the start of the window. This approximation
has a maximum residual initial-condition factor of exp(-24/2). Mechanisms
remain active after onset. Withdrawal, treatment, exercise and organ-specific
lactate fluxes are not modeled.

The physiological rationale for treating concentration as a balance of
appearance and disappearance is supported by human tracer studies. These
studies do not validate the constants used here or establish the model's
accuracy in illness.

- [Stanley et al., systemic lactate kinetics during graded exercise](https://pubmed.ncbi.nlm.nih.gov/4083344/)
- [Hepatic lactate uptake versus leg lactate output during exercise](https://journals.physiology.org/doi/full/10.1152/japplphysiol.00027.2007)

## Native Pulse comparison

`pulse_v23_sync.py` is an opt-in developer tool. It starts the pinned native
engine with the v22 bridge's initial condition mapping and can resume a binary
state at subsequent encounter times. The comparison uses the game's v23
values at the **native source time**, rounded down to Pulse's 20 ms step.
The remainder is reported explicitly. Native values never overwrite game truth.

The checkpoint binds the case hash, initial mapping, engine pin, time, signal
row and binary checksum. Restore checks native time and signals against the
saved row. Native lactate and bicarbonate blood concentrations are converted
from mg/dL to mmol/L using the molar masses in the pinned Pulse substance
definitions. The comparison does not assume these are arterial samples.
Checksums detect corruption and accidental mismatches, and do not
provide authentication. Each call advances at most 60 seconds of native time.
Only mapped initial conditions are applied. Strict mode rejects unmapped or
partially mapped mechanisms. `--allow-partial` exposes the omissions in the
result. The bridge does not dynamically transfer lactate or other game
mechanisms into Pulse, and does not provide bidirectional coupling. This
comparison is separate from the existing Gate A native monitor authority.
For explicitly partial mappings, unsupported mechanisms are omitted. Supported
anaemia causes are scaled together if their mapped haemoglobin reduction exceeds
the pinned bridge's 40% limit. The result lists each adjustment.

Example from the Gate A directory, with the pinned Pulse installation:

```powershell
python -B pulse_v23_sync.py --install D:\pulse-stage1-20261124\build-cv-fix\install --case-seed 0 --time-ms 1025 --checkpoint D:\projects\pulse-v23-checkpoint.json
python -B pulse_v23_sync.py --install D:\pulse-stage1-20261124\build-cv-fix\install --case-seed 0 --time-ms 2029 --checkpoint D:\projects\pulse-v23-checkpoint.json
```

A different case or mapping mode requires a separate checkpoint. Native Pulse
runs in an isolated subprocess because its bindings change process working
directory. The opt-in native test uses `GAME_PULSE_V23_NATIVE=1` and
`GAME_PULSE_INSTALL`. It compares resumed and uninterrupted signals.

## Synchronizing a saved encounter

`pulse_v23_encounter.py` reads a saved Gate A encounter from SQLite in
read-only mode. It binds the developer checkpoint to the database, playthrough,
case version and observed revision. The game database and learner evidence
remain unchanged. Use a private developer checkpoint location.

```powershell
python -B pulse_v23_encounter.py --database D:\\projects\\game.sqlite3 --playthrough PLAY_ID --install D:\\pulse-stage1-20261124\\build-cv-fix\\install --checkpoint D:\\projects\\private-pulse-checkpoint.json --allow-partial
```

Each invocation advances up to 60 seconds of encounter time. Repeat the command
until `remaining_ms` is zero. The result identifies the revision observed and
flags a concurrent encounter change. Strict mode is the default. The lock file
prevents concurrent writers to the checkpoint. If a process is terminated
abnormally, verify that it has stopped before removing its stale lock.
