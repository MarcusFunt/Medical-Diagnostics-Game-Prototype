# Reusable acute volume/glucose mechanisms (engineering only)

The new acute_pathology.py implements a standalone component model using the
same dependency-ordered, unit-checked composition contract as chronic anaemia.
At foundation checkpoint 690f3d9 it was not yet registered. The next checkpoint integrates it in adult-metabolic-v6; see METABOLIC-CASES.md. No real patient-facing diagnosis,
treatment or clinical recommendation uses it.

There are two independent additive drives: primary fluid deficit and
glycaemic drive. Excess glucose above a model threshold feeds a bounded osmotic
loss proxy. Primary and secondary water-loss drives combine through a remaining
volume fraction (rather than overwriting each other). Renal perfusion is a
normalized proxy of their shared deficit. Circulatory and chemistry deltas
derive from that same state; urine glucose and specific gravity use the
underlying glucose excess and deficit. The compatible baseline is explicit and
unit-bound by the projection contract. Invalid values, missing baseline fields,
and inverted resulting pressures fail closed. None of the proxy state values
are actual measured patient volumes or perfusion, and coefficients are not
derived from a clinical population.

Tests exercise normal, isolated and mixed mechanisms; monotonicity over a
20-point severity sweep; shared observations; invalid profiles; overflow-sized
numerical values; and inverted projected pressures. The generic composition
numeric guard now returns a validation error rather than leaking an overflow
exception. Seven focused tests and twelve existing composition/anaemia tests
passed. Broader regression evidence is recorded in OVERNIGHT-DEVELOPMENT.md.

**Next:** register a separate versioned clinical model, preserving v1-v5 and
existing replay identifiers. Distinguish the primary volume cause from
glucose-induced secondary loss, use the same snapshot for measurements and
history, verify diagnostic evidence and uncertainty, then connect a separate
recoverable generation route and browser workflow. Do not equate the current
normalized model with actual measured physiology.

Sources are qualitative: PMID 32386325 (glucose-associated diuresis under
infusion), PMID 8925818 (renal water handling following exercise dehydration)
and PMID 39267587 (central pressure changes during a dehydration experiment).
See the overnight log for links and limits. These studies do not establish the
model's chosen coefficients, clinical thresholds or real-world performance.
