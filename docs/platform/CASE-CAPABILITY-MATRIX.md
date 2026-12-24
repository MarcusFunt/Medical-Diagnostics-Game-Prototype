# Current fictional case capability matrix

Generated from the immutable case-capability and generation registries on the actual overnight branch. This is implemented software availability, **not clinical diagnostic validity**. The first four focused model contracts are retained for consistency and replay; new capabilities remain version-scoped. Investigations that are not listed are not silently returned as normal.

## Focused model contracts

| Model | Focused generation route | Offered investigations (IDs) | Managed numerical/qualitative panels | Offered exams | Synthetic ECG waveform capability |
|---|---|---|---|---|---|
| adult-dyspnoea-v1 | Earlier saved/published/API contract | cbc<br>ferritin<br>chest_xray<br>crp<br>ecg | cbc | general<br>respiratory<br>cardiovascular<br>pallor<br>abdomen | No |
| adult-dyspnoea-v2 | Earlier saved/published/API contract | cbc<br>chemistry<br>abg<br>ferritin<br>chest_xray<br>crp<br>ecg | abg<br>cbc<br>chemistry | general<br>respiratory<br>cardiovascular<br>pallor<br>abdomen | No |
| adult-acute-v3 | new-clinical (legacy implicit v3) | cbc<br>chemistry<br>abg<br>ferritin<br>chest_xray<br>crp<br>ecg<br>urinalysis | abg<br>cbc<br>chemistry<br>urinalysis | general<br>respiratory<br>cardiovascular<br>pallor<br>abdomen | Yes |
| adult-pathology-v4 | new-anaemia | cbc<br>chemistry<br>abg<br>ferritin<br>iron_studies<br>soluble_transferrin_receptor<br>chest_xray<br>crp<br>ecg<br>urinalysis | abg<br>cbc<br>chemistry<br>crp<br>ferritin<br>iron_studies<br>soluble_transferrin_receptor<br>urinalysis | general<br>respiratory<br>cardiovascular<br>pallor<br>abdomen | Yes |
| adult-pathology-v5 | new-anaemia-varied | cbc<br>chemistry<br>abg<br>ferritin<br>iron_studies<br>soluble_transferrin_receptor<br>chest_xray<br>crp<br>ecg<br>urinalysis | abg<br>cbc<br>chemistry<br>crp<br>ferritin<br>iron_studies<br>soluble_transferrin_receptor<br>urinalysis | general<br>respiratory<br>cardiovascular<br>pallor<br>abdomen | Yes |
| adult-metabolic-v6 | new-metabolic | cbc<br>chemistry<br>abg<br>ferritin<br>chest_xray<br>crp<br>ecg<br>urinalysis | abg<br>cbc<br>chemistry<br>urinalysis | general<br>respiratory<br>cardiovascular<br>pallor<br>abdomen | Yes |
| adult-multisystem-v7 | new-multisystem | cbc<br>chemistry<br>abg<br>ferritin<br>iron_studies<br>soluble_transferrin_receptor<br>chest_xray<br>crp<br>ecg<br>urinalysis | abg<br>cbc<br>chemistry<br>crp<br>ferritin<br>iron_studies<br>soluble_transferrin_receptor<br>urinalysis | general<br>respiratory<br>cardiovascular<br>pallor<br>abdomen | Yes |
| adult-respiratory-v8 | new-respiratory | cbc<br>chemistry<br>abg<br>chest_xray<br>crp<br>ecg<br>urinalysis | abg<br>cbc<br>chemistry<br>crp<br>urinalysis | general<br>respiratory<br>cardiovascular<br>pallor<br>abdomen | Yes |
| adult-acid-base-v9 | new-acid-base | cbc<br>chemistry<br>abg<br>chest_xray<br>crp<br>ecg<br>beta_hydroxybutyrate<br>lactate | abg<br>beta_hydroxybutyrate<br>cbc<br>chemistry<br>lactate | general<br>respiratory<br>cardiovascular<br>pallor<br>abdomen | Yes |
| adult-renal-v10 | new-renal | cbc<br>chemistry<br>prior_creatinine<br>urine_sediment | cbc<br>chemistry | general<br>cardiovascular | No |
| adult-cardiac-v11 | new-cardiac | bnp<br>echo_measurements<br>chest_xray | bnp | general<br>respiratory<br>cardiovascular | No |
| adult-hepatic-v12 | new-hepatic | liver_enzymes<br>bilirubin_fractionation | bilirubin_fractionation<br>liver_enzymes | general<br>abdomen | No |
| adult-cardiorenal-v13 | new-cardiorenal | bnp<br>echo_measurements<br>chest_xray<br>renal_function<br>prior_creatinine<br>urine_sediment | bnp<br>renal_function | general<br>respiratory<br>cardiovascular | No |
| adult-water-balance-v14 | new-water-balance | sodium_osmolality<br>urine_osmolality_sodium | sodium_osmolality<br>urine_osmolality_sodium | general | No |

“Managed” identifies versioned patient-state captures; other offered items are bounded authored written reports, historical records, legacy observations or supported artifacts, not arbitrary clinical tests. Synthetic ECG capability is not a validated diagnostic ECG. The v11/v13 echo items are written measurements rather than actual image frames.

## Mixed-practice versions

| Protocol | Families | Explicit route | Notes |
|---|---:|---|---|
| mixed-practice/1 | 5 | `new-practice` | Earlier five-family practice with ideal authored laboratory measurements. |
| mixed-practice/2 | 5 | `new-practice-measured` | Earlier five-family practice, with fictional laboratory variation. |
| mixed-practice/3 | 6 | `new-practice-expanded` | Six possible case families, with fictional laboratory variation. |
| mixed-practice/4 | 9 | `new-practice-comprehensive` | Nine possible fictional case families, including cardiac, hepatic and cardiorenal assessment. |
| mixed-practice/5 | 10 | `new-practice-ten-family` | Ten possible fictional case families, including sodium/water balance with measured variation. |
| mixed-practice/6 | 10 | `new-practice-judgment` | Ten possible fictional families with laboratory variation and an explicit, evidence-bound option to defer a specific diagnosis. |

The authority hides the selected family until feedback for mixed practice. Available investigations and chief complaint remain observable clues. The explicit `unresolved_assessment` option exists only in mixed-practice/6 and requires complete cited workup with no supported modeled conclusion. Earlier deployment and saved cases are not silently reinterpreted.

## Verification map

| Area | Representative automated evidence | Important outstanding gap |
|---|---|---|
| Clinical mechanisms and combined pathologies | `test_acute_composition`, `test_respiratory_pathology`, `test_acid_base_pathology`, `test_renal_pathology`, `test_cardiac_pathology`, `test_hepatic_pathology`, `test_cardiorenal_pathology`, `test_water_balance_pathology` and corresponding case/population tests | Clinical calibration and independent evaluation of assumptions |
| Version compatibility and availability | `test_case_capabilities`, `test_clinical_generation`, historical fingerprints, mixed-practice tests /1–/6 | Add new versions rather than mutate old case definitions |
| Evidence, grading and laboratory variation | `test_anaemia_rubric`, `test_legacy_dyspnoea_rubric`, `test_judgment_practice`, `test_measurement_uncertainty`, `test_clinical_rubric_audit`, `test_clinical_lab_panels` | Evidence sufficiency and cause remain authored; validate quantitatively and clinically |
| Longitudinal and historical evidence | Renal/cardiorenal case tests, `measurement-history.test.mjs`, actual clinical browser walkthrough | More source-supported serial and dynamic observations; no arbitrary threshold fitting |
| Recovery, transaction and projection ownership | `test_interview_transactions`, `test_batched_projection`, `test_recovery_hardening`, `test_bootstrap_efficiency`, browser client/draft/submission tests, cross-language public projection sweep | Manual cross-device and interrupted network validation on the user’s actual environment |
| Native engineering physiology and artifact viewer | Existing Pulse/provider/WF/volume/cine tests and synthetic native browser workflow | Real-world diagnostic capabilities, external source and model validation; native path remains distinct from fictional cases |
| Developer audit and learning progress | Population, HTML, aggregate comparison, rubric and progress unit/actual backend tests | Clinical reference matching and meaningful educational outcomes, not a competence score |

See the overnight implementation log for actual run counts and pass/fail evidence. No new clinical data have been imported as part of this matrix.
