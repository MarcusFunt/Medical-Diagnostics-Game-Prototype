# Adult simulator M1 and M2 progress — 27 December 2026

## Status

M1 has a working, versioned iron/inflammation timing slice and explicit whole-body v16 retirement. General mixed-mechanism timing and the complete ownership audit remain open. M2 has an initial executable benchmark and a revised creatinine mass-balance projection. Independent clinical calibration, the full renal trajectory model and the remaining M2 relationships remain open.

The work starts from the reconciled main at 5699f81b5d9e23fb38cd42349ed17571dd467620. The preserved first batch was cherry-picked as a5aea59 on the separate development branch. The [first-batch report](ADULT-SIMULATOR-M0-M1-2026-12-27.md) remains a historical record. Its statements about v16 replay and the live v18 dependencies are superseded by this report.

## Version and save handling

- Whole-body v16 is a tombstone. Generation and replay are refused. An authorized attempt to open or command a v16 encounter returns `unsupported_model_version` without rewriting the save. Other users still receive the normal access refusal. No automatic migration is provided.
- The unrelated thyroid v16 remains supported. The frozen v16 graph and observation modules remain dependencies of the v19 projection schema. They no longer execute a v16 patient.
- Whole-body v18 now uses versioned copies of its graph, specification, observation and evidence dependencies. Its catalogue was pinned in the first batch. A recorded fixture checks 52 patient profiles and two trajectories per profile against the pre-change values. Tests also patch the live dependencies to confirm isolation.
- Whole-body v19 remains available. Its saved values and released evidence retain their existing contract. The new v20 case version is offered through the timed whole-body generation route. It stores values and binds the case to its version.

## Timing contract

For v20's iron deficiency plus inflammation pattern, each cause has its own age in hours. The old shared marrow clock took the maximum of the two ages. The new graph first calculates the iron-only marrow output, then the additional deficit caused by inflammation. Each contribution approaches its modeled value with its own elapsed time. The inherited 504-hour time constant is an engineering assumption. It has not been fitted to human mixed-anaemia trajectories.

The marginal decomposition gives iron the first contribution and inflammation the remainder. The interaction depends on this ordering. The graph does not track a red-cell age distribution, iron mass balance or hepcidin. Ferritin, serum iron, saturation and the reticulocyte fraction remain immediate projections of current drives. They do not gain an independently calibrated response time. The new timing applies only to the bounded iron/inflammation pattern. Other combinations still use the earlier shared clocks.

A controlled probe uses baseline haemoglobin 135 g/L, ferritin 75 ug/L, iron-deficit severity 0.8 for 90 days and inflammation severity 0.7. The two rows differ only in inflammatory duration.

| Inflammation age | Hb g/L | Ferritin ug/L | Saturation % | Reticulocytes % | MCV fL |
|---|---:|---:|---:|---:|---:|
| 24 hours | 108.15 | 11.68 | 4.50 | 0.46 | 74.14 |
| 2160 hours | 79.35 | 11.68 | 4.50 | 0.46 | 72.49 |

These are synthetic model outputs. The size of the difference has no clinical validation. The direction is the intended temporal distinction. The [Kemna study](https://pubmed.ncbi.nlm.nih.gov/15886319/) supports a relatively rapid iron response to experimental inflammation, but it does not calibrate this chronic mixed case.

Tests cover distinct baselines, single causes, zero duration, equal-age agreement with the previous graph for the shared mass and cell-index outputs, invalid inputs, unique rule ownership, case generation, released samples, grading and restoration. The other marrow mechanisms, volume conservation, oxygen delivery and respiratory compensation still need the wider M1 audit.

## Ownership review

The graph has one rule owner per derived quantity and rejects duplicate owners and cycles. This is a software ownership guarantee. It does not establish physical conservation.

- The previous haemoglobin projection divided haemoglobin mass by the plasma-volume ratio alone. V20 treats the red-cell mass ratio as a haemoglobin-mass proxy. It converts that mass to cell volume using current MCHC, adds plasma volume, and divides haemoglobin mass by total volume. Baseline MCHC is assumed to be 338 g/L. This is a conservation correction under those assumptions. The underlying plasma and red-cell dynamics remain approximations. The old projection is preserved for older versions.
- Renal clearance has a single owner and feeds the creatinine projection. EPO support is a bounded function of nephron loss and tubular injury. It has no feedback from oxygen delivery or a measured EPO concentration.
- Oxygen delivery is a bounded product of relative haemoglobin, saturation and cardiac output. The compensation rule for arterial carbon dioxide uses bicarbonate, ventilatory capacity and other drives. A full closed-loop oxygen and ventilation balance remains unmodeled.

These findings are reasons to audit conservation and feedback before changing the next published model version.

## Creatinine contract

The v20 creatinine rule uses a constant-volume mass balance with concentration in umol/L, production in umol/h, clearance in L/h, volume in L and time in hours. It uses modeled total body water once as the volume proxy. The previous graph multiplied that water volume by 0.6 again. The new rule remains a simplified step response. It assumes constant production and clearance during each interval and does not model changing distribution volume, diet or tubular secretion separately.

The analytical helper handles zero clearance and rejects invalid inputs. Tests check the closed form, steady state, zero-time limit and composition of successive constant-input intervals. The graph's effective clearance is an internal model quantity. No equivalence to measured GFR or eGFR is asserted.

## Benchmark and source comparison

The [generated benchmark](ADULT-HAEMATOLOGY-RENAL-BENCHMARK-2026-12-27.json) records 288 synthetic observations across eight scenarios, three severities, two initial durations, two constitutions and three follow-up offsets. It includes healthy, iron deficiency, inflammation, mixed iron/inflammation, chronic kidney impairment, haemolysis, acute hypoperfusion and kidney impairment with iron deficiency.

Each observation checks finite values, CBC identities and agreement with an independently written solution of the same assumed creatinine equation. All five checks passed for all 288 observations. Agreement with the equation checks the implementation, not its clinical accuracy.

- [Schirm and Scholz 2020](https://pmc.ncbi.nlm.nih.gov/articles/PMC7248076/) describe a compartmental iron and erythropoiesis model. Five iron-deficiency directions and three inflammatory directions agree with the reported qualitative simulation. Three comparisons differ. The graph raises inflammatory ferritin, while the paper reports a decrease in its simulated serum ferritin. The graph lowers the absolute reticulocyte-count proxy in both scenarios, while the paper reports rising reticulocyte numbers. The count proxy is derived from the graph's red-cell count and reticulocyte percentage. The paper's inflammation input and our dimensionless severity have no established numerical mapping.
- [Roy and colleagues 2023](https://pmc.ncbi.nlm.nih.gov/articles/PMC10731587/) model CKD-related EPO production and red-cell lifespan. Both selected directions agree in the severe synthetic comparison. The graph's EPO drive is dimensionless, and Roy assumes iron sufficiency. It cannot validate the combined kidney/iron case.
- [Chen and colleagues 2022](https://pmc.ncbi.nlm.nih.gov/articles/PMC9649480/) report a creatinine compartment model using healthy participants with and without a meat meal. Their estimated distribution volume is not a validated value for these fictional patients. [Chen 2013](https://pubmed.ncbi.nlm.nih.gov/23704286/) discusses kinetic GFR under changing creatinine. Neither source establishes a mapping from our clearance variable to GFR.

The Schirm and Roy articles carry CC BY 4.0 terms. The Schirm article lists a supplementary simulation archive and Roy describes supplementary SimBiology code. Attempts to retrieve the Schirm archive from the publisher, Europe PMC and PMC failed with a server error, timeout and not-found response respectively. The external models were not executed or imported in this batch. Their code and asset terms remain to be verified before reuse. No source-matched numerical validation or independent held-out comparison has been completed.

## Reproduction

From the repository root, using Python 3.11

- `python -m unittest discover -s experiments/gate-a`
- `python -m unittest discover -s platform_tests`
- `python experiments/gate-a/clinical_capability_matrix.py --check`
- `python experiments/gate-a/adult_simulator_inventory.py --check`
- `python experiments/gate-a/adult_haematology_renal_benchmark.py --check`

Use `--write` on a generator only after reviewing the intended change. Native Pulse, browser and live SIWC acceptance were not run in this batch.

## Next work

1. Extend process-specific histories to renal support, haemolysis and other marrow causes, with explicit interaction rules and conservation checks.
2. Recover the official model assets in a suitable environment, verify their individual terms and runtime, and run source-matched bounded comparisons before fitting anything.
3. Add independently timed renal perfusion and tubular injury trajectories, then test changing clearance and distribution assumptions against suitable reference observations.
4. Review the inflammatory ferritin disagreement, reticulocyte response and mixed kidney/iron evidence. Preserve uncertainty when the modeled tests cannot distinguish causes.
5. Expand the haematology and renal cases only when the evidence and source mapping support them.

## Workspace compatibility and acceptance

Retired encounters return an explicit unsupported status to the workspace. The workspace accepts the blocked projection, prevents further commands, and allows selection of another encounter. A pending request with an unsupported response remains available for review. Starting a previously published retired case is also refused.

The workspace unit suite passed 163 tests and the production TypeScript/Vite build passed. Dependencies were copied from the reconciled baseline after checking that both package manifests and lockfiles matched. Focused retirement tests also passed. These checks do not replace interactive browser acceptance or a native Pulse run.

## Additional reference implementation lead

The [nlmixr2lib Roy 2023 vignette](https://nlmixr2.github.io/nlmixr2lib/articles/Roy_2023_erythropoiesis_qsp.html) documents a separate R translation of the Roy model, including steady-state and flux checks. The [package repository](https://github.com/nlmixr2/nlmixr2lib) declares GPL (version 2 or later). This is a useful candidate for a separate reference experiment. It has not been run here. R and Rscript were not found on the development machine. Review the translation assumptions and package terms before using it. It does not supply the Schirm iron model.

## Final validation

The final Windows Python run passed 704 Gate A tests with 26 skipped and 82 platform tests with one skipped. The capability matrix, inventory and benchmark regeneration checks passed. The 163 workspace tests and production build passed. Native Pulse, interactive browser and live SIWC acceptance remain unverified.
