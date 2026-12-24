# Fictional nutritional-marker and neurological assessment

## Scope and evidence

Nine synthetic patterns: cobalamin, folate or iron-store deficit, renal-marker clearance confound, cobalamin + iron, folate + iron, cobalamin + renal, folate + renal, and cobalamin + folate. These are compatible marker-mechanism patterns, not validated disease diagnoses, origin/etiology, prevalence or patient predictions. No actual medical advice, treatment, vitamin dosage, malabsorption cause, immune markers, MRI, EMG, neuropathy subtype, neurodegenerative or psychiatric diagnosis. The chronic synthetic state is intentionally fixed across six hours: repeated observations have their own collection and release identity, but no invented short-term marrow response.

## Primary research reviewed 24 December 2026

- [Savage et al., serum metabolites for cobalamin and folate deficiency](https://pubmed.ncbi.nlm.nih.gov/8154512/): MMA and homocysteine broadly support different biochemical pathways; study used clinically selected deficiency episodes, not an unselected diagnostic rule or population calibration.
- [Lindenbaum et al., neuropsychiatric abnormalities without anaemia or macrocytosis](https://pubmed.ncbi.nlm.nih.gov/3374544/): a subset of a selected case series had neurological symptoms without classical CBC findings. Supports independent neurological and haematological susceptibility, not automatic deficiency from paresthesia or gait change.
- [Chang et al., combined B12 and iron deficiency](https://pubmed.ncbi.nlm.nih.gov/25886860/): MCV often within ordinary range in this selected oral-mucosal-disease cohort. Supports opposing mean-volume pathways; does not establish a general percentage.
- [Bhatia et al., unreliable MCV screening](https://pubmed.ncbi.nlm.nih.gov/23998863/): observed normal and low MCV even with low B12, sometimes concomitant iron deficiency.
- [Solmaz et al., masking of depleted iron reserve](https://pubmed.ncbi.nlm.nih.gov/25825568/): serum iron/ferritin patterns may change with cobalamin deficiency and its resolution. Supports adding a bounded nonspecific ineffective-marrow ferritin influence; no actual therapy modeled.
- [NHANES B12, MMA and functional findings](https://pubmed.ncbi.nlm.nih.gov/32043474/): marker and functional-state overlap; renal function modifies the association. No exact cognitive score inferred from serum B12.
- [Loikas et al., renal confounding of homocysteine and MMA](https://pubmed.ncbi.nlm.nih.gov/17311508/): both functional markers can rise with impaired renal clearance. Supports independent marker-clearance confound; creatinine is only a context proxy, no calculated or measured GFR.
- [Björkegren et al., population-based Swedish marker study](https://pubmed.ncbi.nlm.nih.gov/11350566/): no significant association between vitamin/metabolite markers and CBC indices in that older cohort. Supports broad heterogeneity, not predicting a specific individual's CBC.

## Engineering design

B12 and folate contributors share one bounded one-carbon/marrow function proxy, alongside an iron-store reserve. The shared marrow drives Hb; MCV has opposing relative macro/micro contributions, and one intended mean-cell haemoglobin concentration allows the RBC count to be derived. Haematocrit, MCH, MCHC are derived from rounded released RBC, MCV and Hb. WBC/platelet associations are illustrative and overlap. The B12 neurological-susceptibility proxy varies independently of marrow response, so normal CBC does not rule out the authored neurological report. Renal context contributes to MMA and homocysteine without requiring serum B12/folate to be low. Ferritin depends on iron stores and an independent one-carbon contribution; it is not a calibrated total stores assay.

Evidence rubric uses exact complete panel membership, precise units and temporally compatible collection times. The 15-minute pairing window and numeric marker gates are authored for fixture grading, not transferable clinical cutoffs. Serum vitamin and functional marker panels can be independently ordered. A higher functional marker in renal-context cases is not sufficient by itself to establish vitamin deficiency. CBC and neurological findings are nonspecific and cannot independently establish the hidden nutrient pattern. Missing results are never normal. Broad supported marker conclusions and exact reference agreement are distinct.

## Synthetic audit

The integrated source generated 2,160 deterministic profiles (240 per composition) and 54,000 state-time checks, with no nonfinite values, invalid pressure relations or CBC rounding-identity failures at the tested intervals. The stable chronic state is deliberately reused across the encounter; these are repeated software checks, not 54,000 independent patients. Version fingerprint `df308cba9c766e788c135a5c10ad47d2a3accec1614d4d18b4060f3dfe53f269`.

Of the 240 authored B12-only profiles, 64 reported paresthesia despite both illustrative Hb and MCV being within ordinary ranges. Of the 240 authored B12-plus-iron profiles, 192 had ordinary MCV, despite the opposing latent effects. In the renal-clearance-only profile group (which does not model renal anaemia), 158/240 showed higher MMA with ordinary B12. These intentionally overlapping fixture proportions are not estimates from the cited cohorts, prevalence, sensitivity or specificity. The user must interpret the actual released observation and the debrief separates reference agreement from cited support. Local evidence `nutrition-population-audit.json`.

## Reusable model registration

The new marker family reuses the exact existing CBC/ferritin public labels, delays and measurement definitions without changing older case capabilities. New registry declarations explicitly separate existing-panel reuse from owned new panel IDs and prevent accidental metadata, unit, exam, route or diagnosis collisions. The limited sensation/gait exam is available only in the new family. Older hashes remain pinned.
