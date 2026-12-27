# Adult simulator expansion — first implementation batch

## Scope and baseline

The baseline is `e299e03ed46c92ccafc566662ef7a9dc8571c646` from `origin/main`.
This batch establishes the inventory and characterizes timing and save identity.
It does not establish clinical validity or complete all of M1.

The Windows baseline used Python 3.11.4. From the repository root:

- `python -m unittest discover -s experiments/gate-a` ran 690 tests, 26 skipped, passed.
- `python -m unittest discover -s platform_tests` ran 82 tests, 1 skipped, passed.
- `python experiments/gate-a/clinical_capability_matrix.py --check` passed.

The baseline was tested in a separate worktree. Native Pulse, browser and live-model checks were not run in this batch. The Python skips do not constitute a native or browser acceptance test.

## Inventory

The generated [inventory](ADULT-SIMULATOR-CAPABILITY-INVENTORY-2026-12-27.json) records 26 v18 catalogue conditions, 19 v18 panels, 40 registered mechanisms and the five v19 focused patterns. These counts describe the implementation. They do not measure independently validated diseases.

Each condition links to mechanism names and the common panel inventory. Each panel records units, display precision, reference context, release delay, source symbol and immediate graph inputs. The mechanism register records load effects and clock domains. Quantitative graph outputs, calculated projections and categorical projections are distinguished. The fictional catalogue supplies severity and duration ranges. There are no recorded patient measurements in this inventory.

The ranked gaps count existing catalogue patterns whose declared mechanisms intersect the listed mechanism set. The ranking is a planning proxy. The number of newly playable or validated cases remains unmeasured. In particular, neurological localization and disease-sensitive cardiac signals need separate acceptance criteria.

Regenerate or verify with:

```text
python experiments/gate-a/adult_simulator_inventory.py --write
python experiments/gate-a/adult_simulator_inventory.py --check
```

The [timing fixture](../../experiments/gate-a/fixtures/adult-simulator-m0-timing.json) contains six controlled synthetic scenarios at zero and six hours, including constitution, mechanism ages, clocks, internal drives and released panel rows.

## Timing findings

For a fixed fictional 45-year-old woman with baseline haemoglobin 135 g/L and ferritin 75 ug/L, iron deficiency at severity 0.8 for 90 days plus inflammation at severity 0.7 gives the same mixed findings at the first sample whether inflammation began one day or 90 days earlier.

| Probe at first sample | Haemoglobin (g/L) | Ferritin (ug/L) | Transferrin saturation (%) | Reticulocytes (%) |
|---|---:|---:|---:|---:|
| Iron deficiency, 90 days | 101.04 | 2.82 | 9.03 | 0.57 |
| Inflammation, 1 day | 133.75 | 311.25 | 15.30 | 0.71 |
| Inflammation, 90 days | 108.56 | 311.25 | 15.30 | 0.71 |
| Iron deficiency, 90 days + inflammation, 1 day | 63.86 | 11.68 | 4.50 | 0.46 |
| Iron deficiency, 90 days + inflammation, 90 days | 63.86 | 11.68 | 4.50 | 0.46 |

These are unrounded graph outputs rounded here for display. The player panel applies its own display precision. The equality persists at six hours in the fixture.

In `body_spec.clocks_for`, mechanisms sharing `marrow_hours` use the maximum age. Both iron deficiency and chronic inflammation touch that clock. In `body_model`, `anaemia_progress` uses that clock with a 504-hour exponential time constant. `marrow_output` combines current iron availability, inflammation and other drives. `red_cell_mass_ratio` applies the combined output through the shared progression factor. This is the source of the mixed-duration ambiguity.

Ferritin, serum iron and transferrin saturation have direct current-drive relationships. The reticulocyte projection also lacks a separate inflammatory response clock. These outputs need not share one timescale. The model currently has no separate hepcidin state or explicit red-cell age distribution.

The human study by [Kemna and colleagues](https://pubmed.ncbi.nlm.nih.gov/15886319/) observed a rapid hepcidin and serum-iron response in ten healthy volunteers during experimental inflammation. It supports considering a faster iron response. It does not supply a calibrated mixed-anaemia trajectory for this graph. [Schirm and Scholz](https://doi.org/10.1038/s41598-020-65313-5) provide a more detailed erythropoiesis and iron model for a future bounded comparison. No coefficients were imported or fitted here.

## Ownership review

- Haemoglobin is computed from baseline concentration, `red_cell_mass_ratio` and `dilution_factor`. Plasma volume and dilution have one graph owner each. The dilution calculation is an approximation and needs a conservation review.
- Renal `effective_clearance` combines chronic clearance with acute perfusion and tubular effects. Creatinine and urea use the constant-clearance kinetic helper in `renal_pathology.py`. Effective clearance is a model quantity in L/h, with no established equivalence to measured GFR or eGFR.
- `erythropoietin_drive` feeds marrow output from nephron loss and tubular injury. This is a bounded proxy without an independently calibrated EPO feedback trajectory.
- Oxygen delivery and respiratory compensation remain graph-derived. Their coupling and conservation checks belong to the subsequent cross-system audit.
- The composition engine rejects invalid units, duplicate rule owners, cycles and out-of-range values. The new tests also cover unknown mechanisms, distinct baselines and an invalid baseline.

No physiological equations changed in this batch. The available evidence does not justify choosing numerical time constants for a replacement mixed-mechanism model.

## Save identity

Before the fix, changing the first v18 catalogue severity range caused a saved encounter to reopen as `restore_blocked`. The generator rebuilt the private case from the seed using the changed catalogue, and the authority rejected the mismatch.

The published v18 catalogue is now explicitly pinned in `whole_body_catalogue_v18.py`. The v18 generator, evidence, clinical projection and registry import it directly. The old module name provides compatibility exports. A future catalogue must use a new versioned module and case identity. The regression creates and releases a CBC in a disposable database, changes the catalogue compatibility surface, and confirms that reopening preserves the projection.

This isolates catalogue edits only. The v18 generator's severity escalation still depends on the live graph and evidence rules. Future graph or rubric changes can also change regenerated profiles. Pinning those dependencies or persisting and validating the generated identity remains open. Stored observation checks alone do not solve private case identity.

## Remaining work

1. Complete M1 with a versioned process-specific timing design, evidence-supported comparisons and ownership tests. Preserve the current graph for existing contracts.
2. Finish the v16 retirement decision. The baseline still supports replay of `adult-whole-body-v16`; implement an explicit unsupported or migration outcome before removing its replay dependencies. The unrelated thyroid version remains separate.
3. Start M2 with matched iron, inflammation, renal and mixed benchmarks. Check model assumptions, units and licensing before importing equations.
4. Run native and browser acceptance when the pinned environments are available.

No game GUI, Pulse integration or deployment changes were made in this batch.
