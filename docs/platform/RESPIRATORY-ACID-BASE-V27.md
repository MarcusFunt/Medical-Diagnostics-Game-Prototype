# Respiratory acid–base extension v27

V27 adds primary hyperventilation and a time-dependent bicarbonate response
to the direct CO2 effects of v26 respiratory muscle weakness, increased
dead space and pulmonary vascular obstruction. Seven fictional patterns
cover early and sustained changes, with mixed lactate and ventilatory
disturbances. Existing versioned cases retain their original calculations.

The model applies a rapid buffer response and a slower, first-order renal
response. A 36-hour renal time constant and the reduction in response with
nephron loss are illustrative engineering assumptions. The direct v26
ventilatory effects are held fixed while bicarbonate and downstream
observations are updated. The model does not solve a closed feedback loop.
Other legacy respiratory mechanisms do not receive a new renal response.
The model does not simulate urinary ammonium, titratable acid, treatment,
or recovery after a change in ventilation. Mixed mechanisms and extreme
CO2 values require particular caution.

The optional investigation reports expected acute and steady-state
bicarbonate for an isolated respiratory disturbance. These are comparison
estimates using a 24 mmol/L reference at 40 mmHg and CO2 values bounded to
20–70 mmHg. They do not establish chronicity or exclude a metabolic disorder.
The game grades released measurements, including paired lactate and anion
gap results collected within an hour.

## Evidence and limits

The chronic hypercapnia slope of 0.476 mmol/L per mmHg comes from a
prospective study of 28 stable outpatients with preserved kidney function:
[Secondary Response to Chronic Respiratory Acidosis in Humans](https://doi.org/10.1016/j.ekir.2018.06.001).
The chronic hypocapnia slope of 0.41 comes from a small controlled human
study at altitude:
[Chronic Respiratory Alkalosis](https://doi.org/10.1056/NEJM199105163242003).
Acute slopes are approximate teaching values. These studies do not validate
the time constants, renal reserve scaling, or mixed-case predictions.
The reference estimates are not intended for clinical decision making.

The optional Pulse adapter rejects unsupported mechanisms in strict mode.
Partial mode reports omitted mechanisms and compares available native signals
without changing game truth. The pinned Pulse engine accepts ages up to 65.
Set GAME_PULSE_V27_NATIVE=1 and GAME_PULSE_INSTALL to run native continuation.
