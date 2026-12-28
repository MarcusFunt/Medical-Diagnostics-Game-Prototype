# Pulmonary exchange extension v26

## Model

V26 adds six independently timed mechanisms for low ventilation/perfusion
ratio, diffusion limitation, intrapulmonary shunt, increased dead space,
pulmonary vascular gas-exchange impairment and respiratory muscle weakness.
Nine fictional cases include mixed mechanisms. The existing v25 and earlier
case models remain pinned.

The model calculates alveolar oxygen pressure using a sea-level pressure of
760 mmHg, water vapour pressure of 47 mmHg and an assumed respiratory
exchange ratio of 0.8. It mixes ideal capillary and venous oxygen contents
and numerically solves for arterial oxygen pressure using the shared
haemoglobin concentration and oxygen dissociation curve. The new state
feeds downstream blood gases, oxygen saturation, oxygen delivery and
clinical projections. The older lactate history integrator is not recomputed
from the new pulmonary mechanism. Renal compensation for chronic
hypercapnia is not explicitly modeled.

The developer model accepts an inspired oxygen fraction from 0.21 to 1.
Game cases use room air. Two panels expose calculated gas-exchange and
volumetric-capnography estimates alongside the existing arterial blood gas.
The oxygen response is a model query, not an intervention in the game.

## Limits

The non-shunt gradient, response time scales, ventilation effects and
fixed 70% mixed venous saturation are illustrative. Venous oxygen pressure
is capped at the modeled capillary pressure in extreme states. There is no
explicit regional V/Q distribution, evolving atelectasis, oxygen toxicity,
altitude, ventilator mechanics, cardiovascular response to vascular
obstruction, or treatment model. The Enghoff estimate is derived from
modelled mixed expired CO2 and arterial CO2. It is not a direct measurement
of anatomical dead space. A–a gradients and P/F ratios are context dependent.
The case rubrics grade patterns and do not infer a specific cause from ABG.

The gas-exchange relationships were informed by
[Advances in gas-exchange physiology and pathophysiology](https://pmc.ncbi.nlm.nih.gov/articles/PMC12260787/).
A [study of oxygen breathing in acute lung injury](https://pubmed.ncbi.nlm.nih.gov/10619793/)
examined time-dependent changes during oxygen exposure. V26 holds its
mechanism strengths fixed during a query and does not reproduce those
changes. These sources do not validate the model coefficients or cases.

## Pulse and verification

The optional Pulse adapter reports unmapped mechanisms. Strict mode rejects
them. Partial mode compares available native signals at the native clock;
it does not simulate the new pulmonary mechanisms in Pulse or overwrite
game truth. The pinned engine accepts patients up to 65 years old; the
adapter rejects older patients before starting a native worker.
Set GAME_PULSE_V26_NATIVE=1 with the pinned Pulse installation
to run native continuation tests. Run workspace/verify-pulmonary.mjs from
experiments/platform-shell-spike with Chrome or Edge and the configured
Python runtime for browser acceptance.

Tests check gas-equation and oxygen-content consistency, response direction,
mixed histories, bounded inputs, observation ownership, pattern evidence,
release and recovery, and strict versus partial Pulse mapping. Independent
clinical calibration and clinical review remain outstanding.
