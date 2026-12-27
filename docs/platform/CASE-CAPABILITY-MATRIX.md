# Current fictional case capability matrix

Generated from the immutable case-capability and generation registries. This describes implemented software availability, **not clinical diagnostic validity**. Older versions are retained for consistency and replay; new capabilities remain version-scoped.

Reproduce with `python experiments/gate-a/clinical_capability_matrix.py --check` from the repository root; use `--write` after a deliberate capability change.

Retired whole-body version adult-whole-body-v16 cannot be generated or restored. The separate thyroid v16 contract remains supported.

## Focused model contracts

| Model | Generation route | Offered investigations (IDs) | Managed panels | Offered exams | Synthetic ECG waveform |
|---|---|---|---|---|---|
| adult-dyspnoea-v1 | No explicit generation route (legacy/API contract) | cbc<br>ferritin<br>chest_xray<br>crp<br>ecg | cbc | general<br>respiratory<br>cardiovascular<br>pallor<br>abdomen | No |
| adult-dyspnoea-v2 | No explicit generation route (legacy/API contract) | cbc<br>chemistry<br>abg<br>ferritin<br>chest_xray<br>crp<br>ecg | abg<br>cbc<br>chemistry | general<br>respiratory<br>cardiovascular<br>pallor<br>abdomen | No |
| adult-acute-v3 | `new-clinical` | cbc<br>chemistry<br>abg<br>ferritin<br>chest_xray<br>crp<br>ecg<br>urinalysis | abg<br>cbc<br>chemistry<br>urinalysis | general<br>respiratory<br>cardiovascular<br>pallor<br>abdomen | Yes |
| adult-pathology-v4 | `new-anaemia` | cbc<br>chemistry<br>abg<br>ferritin<br>iron_studies<br>soluble_transferrin_receptor<br>chest_xray<br>crp<br>ecg<br>urinalysis | abg<br>cbc<br>chemistry<br>crp<br>ferritin<br>iron_studies<br>soluble_transferrin_receptor<br>urinalysis | general<br>respiratory<br>cardiovascular<br>pallor<br>abdomen | Yes |
| adult-pathology-v5 | `new-anaemia-varied` | cbc<br>chemistry<br>abg<br>ferritin<br>iron_studies<br>soluble_transferrin_receptor<br>chest_xray<br>crp<br>ecg<br>urinalysis | abg<br>cbc<br>chemistry<br>crp<br>ferritin<br>iron_studies<br>soluble_transferrin_receptor<br>urinalysis | general<br>respiratory<br>cardiovascular<br>pallor<br>abdomen | Yes |
| adult-metabolic-v6 | `new-metabolic` | cbc<br>chemistry<br>abg<br>ferritin<br>chest_xray<br>crp<br>ecg<br>urinalysis | abg<br>cbc<br>chemistry<br>urinalysis | general<br>respiratory<br>cardiovascular<br>pallor<br>abdomen | Yes |
| adult-multisystem-v7 | `new-multisystem` | cbc<br>chemistry<br>abg<br>ferritin<br>iron_studies<br>soluble_transferrin_receptor<br>chest_xray<br>crp<br>ecg<br>urinalysis | abg<br>cbc<br>chemistry<br>crp<br>ferritin<br>iron_studies<br>soluble_transferrin_receptor<br>urinalysis | general<br>respiratory<br>cardiovascular<br>pallor<br>abdomen | Yes |
| adult-respiratory-v8 | `new-respiratory` | cbc<br>chemistry<br>abg<br>chest_xray<br>crp<br>ecg<br>urinalysis | abg<br>cbc<br>chemistry<br>crp<br>urinalysis | general<br>respiratory<br>cardiovascular<br>pallor<br>abdomen | Yes |
| adult-acid-base-v9 | `new-acid-base` | cbc<br>chemistry<br>abg<br>chest_xray<br>crp<br>ecg<br>beta_hydroxybutyrate<br>lactate | abg<br>beta_hydroxybutyrate<br>cbc<br>chemistry<br>lactate | general<br>respiratory<br>cardiovascular<br>pallor<br>abdomen | Yes |
| adult-renal-v10 | `new-renal` | cbc<br>chemistry<br>prior_creatinine<br>urine_sediment | cbc<br>chemistry | general<br>cardiovascular | No |
| adult-cardiac-v11 | `new-cardiac` | bnp<br>echo_measurements<br>chest_xray | bnp | general<br>respiratory<br>cardiovascular | No |
| adult-hepatic-v12 | `new-hepatic` | liver_enzymes<br>bilirubin_fractionation | bilirubin_fractionation<br>liver_enzymes | general<br>abdomen | No |
| adult-cardiorenal-v13 | `new-cardiorenal` | bnp<br>echo_measurements<br>chest_xray<br>renal_function<br>prior_creatinine<br>urine_sediment | bnp<br>renal_function | general<br>respiratory<br>cardiovascular | No |
| adult-water-balance-v14 | `new-water-balance` | sodium_osmolality<br>urine_osmolality_sodium | sodium_osmolality<br>urine_osmolality_sodium | general | No |
| adult-adrenal-v15 | `new-adrenal` | sodium_osmolality<br>urine_osmolality_sodium<br>basal_adrenal_markers | basal_adrenal_markers<br>sodium_osmolality<br>urine_osmolality_sodium | general<br>abdomen | No |
| adult-thyroid-v16 | `new-thyroid` | thyroid_function | thyroid_function | general<br>cardiovascular | No |
| adult-nutrition-v17 | `new-nutrition` | cbc<br>ferritin<br>nutritional_vitamin_markers<br>nutritional_functional_markers | cbc<br>ferritin<br>nutritional_functional_markers<br>nutritional_vitamin_markers | general<br>neuro_sensation_gait | No |
| adult-whole-body-v18 | `new-whole-body` | wb_cbc<br>wb_chemistry<br>wb_abg<br>wb_iron_studies<br>wb_haematinics<br>wb_inflammatory_markers<br>wb_liver_enzymes<br>wb_bilirubin_fractionation<br>wb_haemolysis_markers<br>wb_coagulation<br>wb_thyroid_function<br>wb_basal_adrenal_markers<br>wb_natriuretic_peptide<br>wb_echo_measurements<br>wb_sodium_osmolality<br>wb_urine_chemistry<br>wb_urinalysis<br>wb_ketone_markers<br>wb_respiratory_function | wb_abg<br>wb_basal_adrenal_markers<br>wb_bilirubin_fractionation<br>wb_cbc<br>wb_chemistry<br>wb_coagulation<br>wb_echo_measurements<br>wb_haematinics<br>wb_haemolysis_markers<br>wb_inflammatory_markers<br>wb_iron_studies<br>wb_ketone_markers<br>wb_liver_enzymes<br>wb_natriuretic_peptide<br>wb_respiratory_function<br>wb_sodium_osmolality<br>wb_thyroid_function<br>wb_urinalysis<br>wb_urine_chemistry | general<br>cardiovascular<br>respiratory<br>abdomen<br>neurological | No |
| adult-whole-body-v19 | `new-whole-body-focused` | cbc<br>chemistry<br>abg<br>iron_studies<br>crp<br>bnp<br>echo_measurements<br>ferritin<br>nutritional_vitamin_markers<br>nutritional_functional_markers | abg<br>bnp<br>cbc<br>chemistry<br>crp<br>echo_measurements<br>ferritin<br>iron_studies<br>nutritional_functional_markers<br>nutritional_vitamin_markers | general<br>respiratory<br>cardiovascular<br>abdomen | No |
| adult-whole-body-v20 | `new-whole-body-timed` | cbc<br>chemistry<br>abg<br>iron_studies<br>crp<br>bnp<br>echo_measurements<br>ferritin<br>nutritional_vitamin_markers<br>nutritional_functional_markers | abg<br>bnp<br>cbc<br>chemistry<br>crp<br>echo_measurements<br>ferritin<br>iron_studies<br>nutritional_functional_markers<br>nutritional_vitamin_markers | general<br>respiratory<br>cardiovascular<br>abdomen | No |
| adult-whole-body-v21 | `new-whole-body-histories` | cbc<br>chemistry<br>abg<br>iron_studies<br>crp<br>bnp<br>echo_measurements<br>ferritin<br>nutritional_vitamin_markers<br>nutritional_functional_markers | abg<br>bnp<br>cbc<br>chemistry<br>crp<br>echo_measurements<br>ferritin<br>iron_studies<br>nutritional_functional_markers<br>nutritional_vitamin_markers | general<br>respiratory<br>cardiovascular<br>abdomen | No |
| adult-whole-body-v22 | `new-whole-body-quantities` | cbc<br>chemistry<br>abg<br>iron_studies<br>crp<br>bnp<br>echo_measurements<br>ferritin<br>nutritional_vitamin_markers<br>nutritional_functional_markers<br>oxygen_transport<br>renal_calculations<br>acid_base_calculations<br>reticulocyte_calculations | abg<br>acid_base_calculations<br>bnp<br>cbc<br>chemistry<br>crp<br>echo_measurements<br>ferritin<br>iron_studies<br>nutritional_functional_markers<br>nutritional_vitamin_markers<br>oxygen_transport<br>renal_calculations<br>reticulocyte_calculations | general<br>respiratory<br>cardiovascular<br>abdomen | No |
| adult-whole-body-v23 | `new-whole-body-trajectories` | cbc<br>chemistry<br>abg<br>iron_studies<br>crp<br>bnp<br>echo_measurements<br>ferritin<br>nutritional_vitamin_markers<br>nutritional_functional_markers<br>oxygen_transport<br>renal_calculations<br>acid_base_calculations<br>reticulocyte_calculations<br>lactate_kinetics | abg<br>acid_base_calculations<br>bnp<br>cbc<br>chemistry<br>crp<br>echo_measurements<br>ferritin<br>iron_studies<br>lactate_kinetics<br>nutritional_functional_markers<br>nutritional_vitamin_markers<br>oxygen_transport<br>renal_calculations<br>reticulocyte_calculations | general<br>respiratory<br>cardiovascular<br>abdomen | No |
| adult-whole-body-v24 | `new-whole-body-extended` | cbc<br>chemistry<br>abg<br>iron_studies<br>crp<br>bnp<br>echo_measurements<br>ferritin<br>nutritional_vitamin_markers<br>nutritional_functional_markers<br>oxygen_transport<br>renal_calculations<br>acid_base_calculations<br>reticulocyte_calculations<br>lactate_kinetics<br>coagulation_screen<br>platelet_fibrin_markers<br>mineral_metabolism<br>mineral_hormones<br>hypoglycaemia_sample | abg<br>acid_base_calculations<br>bnp<br>cbc<br>chemistry<br>coagulation_screen<br>crp<br>echo_measurements<br>ferritin<br>hypoglycaemia_sample<br>iron_studies<br>lactate_kinetics<br>mineral_hormones<br>mineral_metabolism<br>nutritional_functional_markers<br>nutritional_vitamin_markers<br>oxygen_transport<br>platelet_fibrin_markers<br>renal_calculations<br>reticulocyte_calculations | general<br>respiratory<br>cardiovascular<br>abdomen | No |
| adult-whole-body-v25 | `new-whole-body-leukocytes` | cbc<br>chemistry<br>abg<br>iron_studies<br>crp<br>bnp<br>echo_measurements<br>ferritin<br>nutritional_vitamin_markers<br>nutritional_functional_markers<br>oxygen_transport<br>renal_calculations<br>acid_base_calculations<br>reticulocyte_calculations<br>lactate_kinetics<br>coagulation_screen<br>platelet_fibrin_markers<br>mineral_metabolism<br>mineral_hormones<br>hypoglycaemia_sample<br>leukocyte_differential | abg<br>acid_base_calculations<br>bnp<br>cbc<br>chemistry<br>coagulation_screen<br>crp<br>echo_measurements<br>ferritin<br>hypoglycaemia_sample<br>iron_studies<br>lactate_kinetics<br>leukocyte_differential<br>mineral_hormones<br>mineral_metabolism<br>nutritional_functional_markers<br>nutritional_vitamin_markers<br>oxygen_transport<br>platelet_fibrin_markers<br>renal_calculations<br>reticulocyte_calculations | general<br>respiratory<br>cardiovascular<br>abdomen | No |

Managed panels have versioned patient-state captures. Other offered items may be bounded authored written reports, historical records, legacy observations or supported artifacts. Echo measurements are written reports, not image frames. Synthetic ECG capability is not validated diagnostic ECG. Investigations outside the underlying family scope do not become fabricated normal results.

## Practice protocols

| Protocol | Families | Explicit route | Fictional measurement variation | Shared menu (investigations/exams) | Evidence-bound deferral |
|---|---:|---|---|---|---|
| mixed-practice/1 | 5 | `new-practice` | No | No | No |
| mixed-practice/2 | 5 | `new-practice-measured` | Yes | No | No |
| mixed-practice/3 | 6 | `new-practice-expanded` | Yes | No | No |
| mixed-practice/4 | 9 | `new-practice-comprehensive` | Yes | No | No |
| mixed-practice/5 | 10 | `new-practice-ten-family` | Yes | No | No |
| mixed-practice/6 | 10 | `new-practice-judgment` | Yes | No | Yes |
| mixed-practice/7 | 10 | `new-practice-shared` | Yes | 21/5 | Yes |
| mixed-practice/8 | 11 | `new-practice-eleven` | Yes | 22/5 | Yes |
| mixed-practice/9 | 13 | `new-practice-thirteen` | Yes | 25/6 | Yes |
| mixed-practice/10 | 7 | `new-practice-overlap` | Yes | 25/6 | Yes |
| focused-judgment/adrenal/1 | 1 | `new-judgment-adrenal` | Yes | No | Yes |
| focused-judgment/nutrition/1 | 1 | `new-judgment-nutrition` | Yes | No | Yes |
| focused-judgment/thyroid/1 | 1 | `new-judgment-thyroid` | Yes | No | Yes |

Mixed practice hides its selected family until feedback. Shared-menu versions reduce initial menu clues, but clinical presentation and later out-of-scope responses remain observable. Focused judgment versions explicitly disclose the broad family. Measurement variation applies to supported managed measurements only. Deferral is a sole conclusion and requires evidence-bound workup without a supported modeled conclusion; it is not a real clinical decision rule.

## Verification and limitations

| Area | Representative automated evidence | Outstanding gap |
|---|---|---|
| Clinical mechanisms and combined pathologies | Versioned pathway and population tests; adrenal, thyroid and nutrition authority tests | Clinical calibration and independent evaluation of assumptions |
| Version compatibility and availability | `test_case_capabilities`, `test_clinical_generation`, `test_focused_judgment`, `test_thirteen_family_practice` | Add new versions rather than mutate old case definitions |
| Evidence and grading | `test_clinical_rubric_audit`, `test_measurement_uncertainty`, `test_focused_judgment` and family-specific evidence tests | Evidence sufficiency remains authored |
| Timing and provenance | `test_clinical_collection_projection`, `measurement-history.test.mjs`, cancellation and evidence annotation browser tests | More source-supported serial and dynamic observations |
| Recovery and ownership | `test_interview_transactions`, `test_batched_projection`, `test_recovery_hardening`, browser client/draft/submission and projection checks | Manual cross-device and interrupted network validation |
| Native engineering physiology and artifact viewer | Existing Pulse/provider/waveform/volume/cine tests and synthetic native browser workflow | Real-world diagnostic capabilities and independent validation |
| Developer audit and learning progress | Population, aggregate comparison, rubric and progress tests | Educational outcomes are not a competence score |

Version and replay fingerprints, acquisition consistency, synthetic population and rubric audits, cross-language public projection checks, and browser workflows are tracked in the [Christmas development log](CHRISTMAS-DEVELOPMENT.md) and [overnight implementation log](OVERNIGHT-DEVELOPMENT.md). The native Pulse/PME engineering path remains distinct from the fictional case models. Clinical calibration, independent human review, real-world diagnostic validity, and manual cross-device verification remain outstanding. No patient data are imported by this generator.
