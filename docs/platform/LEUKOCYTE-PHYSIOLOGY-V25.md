# Whole-body leukocyte extension v25

## Scope

V25 retains the v24 graph and adds eight independently timed leukocyte
mechanisms. The absolute differential is reconstructed into a shared total
white-cell count and neutrophil fraction. The existing CBC and the new
absolute differential therefore report the same neutrophil count, subject
to display rounding.

| Mechanism | Modeled effect |
| --- | --- |
| Neutrophil production loss | Selective reduction in neutrophils |
| Neutrophil consumption | Faster selective reduction |
| Neutrophil demargination | Increased circulating neutrophils |
| Lymphocyte depletion or expansion | Selective change in lymphocytes |
| Eosinophil expansion | Increased eosinophils |
| Monocyte expansion | Increased monocytes |
| Leukocyte production loss | Reduced circulating lineages |

Eleven fictional scenarios include mixed eosinophilia and neutropenia,
infection with lymphopenia, and platelet and neutrophil abnormalities.
Each case uses a shared measurement state and an evidence-bound rubric.
Earlier case versions retain their original graph and panels.

## Limitations

The model partitions the previous white-cell remainder using fixed fractions.
Its response scales and thresholds are illustrative assumptions.

The executable leukocyte_reference_audit.py compares the default healthy
snapshot with published combined-sex medians and available intervals from
433 adults in Ibb City, Yemen. The non-neutrophil allocation was adjusted
using those medians as a descriptive guide. The model still differs from
the cohort median by +1.30 for total white cells and +1.375 for neutrophils
in units of 10^9/L. This single-cohort comparison is not population
validation. The paper's prose gives a percentage interval for absolute
lymphocytes, so the audit omits that interval.
The model does not resolve marrow maturation, clonal disease, medication
effects, smear morphology, infection causes or treatment responses.
Counts alone cannot identify the cause of an abnormality.

The [European Hematology Association consensus](https://pmc.ncbi.nlm.nih.gov/articles/PMC10065839/)
informed the focus on absolute neutrophil counts and contextual interpretation.
It does not validate these equations or simulated values. The [CBC reference study](https://doi.org/10.2147/JBM.S488050) supplies the descriptive comparison. Independent
quantitative calibration and clinical review remain outstanding.

## Pulse and verification

The optional v25 Pulse comparison reuses the native clock and checkpoint
binding. Strict mode rejects unmapped mechanisms. Partial mode lists all
unmapped mechanisms and does not claim native leukocyte simulation.

Run the Gate A and workspace suites. Set GAME_PULSE_V25_NATIVE=1 with the
pinned Pulse installation to exercise native continuation. Run
workspace/verify-leukocytes.mjs from experiments/platform-shell-spike with
Chrome or Edge and the configured Python runtime for browser acceptance.
Tests cover lineage conservation, selective and mixed effects, independent
onsets, case variations, invalid inputs, units, release, restoration and grading.
