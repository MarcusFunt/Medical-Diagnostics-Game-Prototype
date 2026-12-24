# Varied anaemia teaching cases (adult-pathology-v5)

## Purpose

Generate more diagnostically challenging chronic anaemia presentations using the
same reusable iron-store/inflammation composition as v4. The v4 model, its
starter cases, and existing generation request identities remain intact.
Use **Generate varied anaemia assessment** in the React workspace. A distinct
route (new-anaemia-varied) means a lost v4 start response is never retargeted.
The version, seed, selected pathologies and bounded phenotype are stored in the
private case; the ordinary player sees only its age, symptoms, examination
and released results. Profile integrity is rechecked on reconstruction.

The deterministic generator uses domain-separated SHA-256 draws, with distinct
severity values for each component and independent demographic and physiological
covariates. It selects only an anaemic teaching slice by deterministic bounded
rejection instead of clamping haemoglobin or changing diagnoses. Values are
NOT fitted to a population. Repeated measurements in the chronic model remain
constant; each collection has its own identity and timestamp. Biological and
assay variability across cases is represented illustratively, not measured noise.

## Mechanism

Iron deficiency reduces modeled iron stores; inflammation restricts available
iron and marrow drive. Derived haemoglobin and red cell indices share a state.
Ferritin uses an independent baseline store scale and inflammatory response.
Serum iron and transferrin jointly determine saturation. Soluble transferrin
receptor includes baseline variation and a store-deficit term modulated by
marrow drive, and CRP has a variable inflammatory response. Joint symptoms and
heavier periods are separate authored patient reports rather than direct
diagnosis switches. Heavy periods are not assigned to male or older (50+)
profiles; age is not a prediction of menstruation. Other physiological systems
reuse the bounded normal v3 baseline. This is intentionally not a comprehensive
haematology/renal/immune model.

## Deterministic design coverage

1,200 fictional profiles (seeds 0-1199; exactly 400 per pattern), sampled
directly from the implementation after the demographic/CRP regression fix.

| Measurement | Iron deficiency | Inflammation | Coexisting |
|---|---:|---:|---:|
| Hb, g/L | 86-129 | 88-129 | 76-122 |
| MCV, fL | 69.8-87.8 | 80.4-94.3 | 67.9-86.2 |
| Ferritin, ug/L | 9.5-66.3 | 108.3-241.2 | 31.4-157.3 |
| sTfR, mg/L | 1.71-3.69 | 0.8-2.6 | 1.42-3.44 |
| TSAT, % | 0.4-15.7 | 6.7-30.8 | 0.2-10.7 |
| CRP, mg/L | 0.6-6.2 | 4.1-49.1 | 3.4-46.6 |
| sTfR > modeled 2.2, count | 315 | 89 | 245 |
| CRP > modeled 5, count | 86 | 395 | 394 |
| Persistent joint symptoms, count | 63 | 246 | 241 |
| Distinct ages | 39 | 39 | 39 |

The earlier draft inherited an age-modulo formula that exactly encoded hidden
pattern; regression testing found and removed it. A second draft had disjoint
CRP ranges; the final new generator overlaps those ranges. The older v1-v4
models deliberately remain unchanged for recovery. The table does not represent
prevalence, clinical likelihood ratios, assay sensitivity or specificity.
The profile family still omits healthy controls, other anaemia causes, acute
changes, treatment response, detailed measurement noise and patient-level
clinical validation. A ferritin threshold may still strongly distinguish some
synthetic subgroups. Do not treat the illustrative rubric as diagnostic advice.

## Sources informing qualitative variation (not calibrated coefficients)

- Skikne et al., Am J Hematol 2011;86:923-927,
  [PMID 21812017](https://pubmed.ncbi.nlm.nih.gov/21812017/).
  Prospective multicentre study showed imperfect discrimination by sTfR and
  better discrimination when interpreting additional iron markers.
- [PMID 38224988](https://pubmed.ncbi.nlm.nih.gov/38224988/) — rheumatology
  cohort's abstract reports correlations with inflammatory markers and
  substantial receptor variability.
- [PMID 16435056](https://pubmed.ncbi.nlm.nih.gov/16435056/) — microcytic
  anaemia sample had broad receptor variability across categories.
- Existing qualitative mechanism references in PATHOLOGY-COMPOSITION.md.

The latter two abstracts were available through indexed PubMed results; live
article pages returned a CAPTCHA, so full papers were not reviewed. These
observations justify testing overlap rather than forcing perfect separation;
the selected numerical bounds are illustrative engineering fixtures.
