# Adult adrenal-axis assessment (v15, fictional)

## Scope

Five authored types: primary-like adrenal hormone-deficit pattern, central-like adrenal hormone-deficit pattern, extrarenal solute loss, and coexistence of either hormone pattern with solute loss. Components are generated independently with varied severity, baseline values, response gains and qualitative symptom reports. These are engineering fixtures, **not estimates of prevalence or actual clinical diagnosis**. No stimulation test, measured renin/aldosterone, thyroid workup, autoimmune or pituitary etiology, glucocorticoid treatment, neurological risk model or clinical calibration. The time axis is elapsed fictional encounter time, not an actual time-of-day endocrine model. Basal cortisol and ACTH are an illustrative paired marker report, not laboratory-validated measurements or a diagnostic test.

## Relationships and ownership

The primary-like component drives both glucocorticoid deficit and a variable mineralocorticoid-loss proxy. The central-like component drives glucocorticoid deficit but does not assume primary mineralocorticoid loss. They cannot coexist in this authored origin-pattern model. Extrarenal loss is independent. A single exchangeable-solute/body-water ratio produces the sodium concentration; the model has a distinct volume-deficit and antidiuresis proxy. The model **does not claim to measure or simulate actual ADH, secretion/clearance, total body sodium or kidney filtration**. Potassium, glucose, vascular reserve, urea and creatinine are bounded illustrative effects sharing these drivers. Spot urine sodium and osmolality are not excretion rates. Calculated effective osmolarity uses released sodium and glucose; calculated total adds urea, with a separate authored measured-osmolality proxy whose units differ. No deterministic treatment simulation or real decision rules.

The basal cortisol marker reflects baseline, nonspecific stress and modeled reduced reserve, with a broad response gain. ACTH rises in the primary-like pattern and is reduced in the central-like pattern. Group distributions overlap; a single marker need not support an exact reference. All patient properties and reports are authored and version-pinned. Supported assessments: general and abdominal examination; sodium/osmolality panel, paired spot urine, and paired basal cortisol/ACTH. CBC, ABG, ECG, other endocrine tests and physical imaging are not modeled and never returned as invented normal observations. The model's patient history can answer specific weight change, skin change, salt craving, nausea, confusion and GI loss topics, when authored; unrelated history, family history and medications remain explicitly unknown.

## Qualitative evidence reviewed

- [Human vasopressin/osmoregulation study in adrenal insufficiency](https://pubmed.ncbi.nlm.nih.gov/8263145/) supports impaired water handling and hypo-osmolar sodium disturbance; small sample, not a population calibration.
- [Osmoregulation in three adrenal insufficiency cases](https://pubmed.ncbi.nlm.nih.gov/9010716/) supports varied mechanisms of impaired dilution, so antidiuresis is a proxy, not a measured hormone.
- [Prospective euvolaemic hyponatraemia cohort](https://pubmed.ncbi.nlm.nih.gov/27271953/) shows overlapping secondary adrenal insufficiency and SIAD-like observations. Does not justify labeling all low sodium as an endocrine disorder.
- [Adult primary versus secondary adrenal insufficiency university-centre series](https://pubmed.ncbi.nlm.nih.gov/40358484/) supports nonspecific symptoms and different potassium/ACTH trends, not mandatory findings.
- [Comparative glucocorticoid and potassium-handling study](https://pubmed.ncbi.nlm.nih.gov/8264146/) supports effects on renal potassium handling in both deficit patterns; primary mineralocorticoid loss is not a perfect potassium classifier.
- [Multicentre study of basal morning cortisol](https://pubmed.ncbi.nlm.nih.gov/39848260/) supports substantial overlapping basal-marker distributions. No diagnostic threshold copied; no dynamic confirmation modeled.
- [Routine serum cortisol and sodium analysis](https://pubmed.ncbi.nlm.nih.gov/28856224/) supports the influence of nonspecific illness stress on cortisol and warns against equating hyponatraemia with adrenal deficit.
- [Retrospective paired cortisol/ACTH pilot](https://pubmed.ncbi.nlm.nih.gov/23729816/) supports primary-vs-central marker directionality, not use of their numerical ratio as a clinical rule.
- [Hypothyroidism and hyponatraemia: association versus causality](https://pubmed.ncbi.nlm.nih.gov/28351291/) supports keeping other etiologies separate rather than inventing thyroid-related sodium changes.

## Evidence binding and limitations

The fictional rubric treats a low paired basal marker and higher/lower ACTH direction as compatible illustrative pathways only. Numerical gates are fixed engineering values, not clinical reference thresholds, no diagnostic or treatment advice. A malformed body, duplicate or wrong-unit measurement, unmatched marker fragments or absent source time cannot establish an observation; uncited results cannot establish cited evidence support. Separate reference agreement, evidence support, differential, completed core investigations and unassessed written reasoning. Broad cautious conclusions are supported when compatible released evidence exists but does not support a specific modeled reference pathway. A correct guess earns reference agreement but no cited evidence credit. A supported alternate conclusion can still be different from the hidden reference. Urine/serum pairing uses the existing fictional 15-minute source-time rule (not clinical guidance).

## Synthetic population engineering audit

1,200 authored profiles, 240 per pattern, 30,000 state-time points from 0 to 6 h at 15-min intervals. No finite/bound/derived-identity violations observed. 38–39 distinct ages per pattern. Selected **min–max initial ranges**, not clinical data or distributions, prevalence or validated ranges:

| Pattern | Sodium (mmol/L) | Potassium (mmol/L) | Cortisol (nmol/L) | ACTH (pg/mL) |
|---|---:|---:|---:|---:|
| Primary-like | 121.7–139.5 | 3.91–5.85 | 48.6–453.5 | 31.1–196.1 |
| Central-like | 124.1–140.6 | 3.69–4.73 | 48.8–443.3 | 3.8–36.8 |
| Solute loss | 131.7–142.2 | 3.06–4.46 | 234.5–678.4 | 12.4–47.9 |
| Primary-like + loss | 120.8–137.3 | 3.39–5.26 | 65.5–478.2 | 24.6–172.6 |
| Central-like + loss | 122.4–138.8 | 3.27–4.54 | 78.3–482.1 | 4.6–34.4 |

Overlap is deliberate and bounded; labels should not be inferred reliably from a single marker. The modeled population is not independent clinical observations and not tuned for artificial diagnostic accuracy. The ACTH response was broadened in the prototype after red-first overlap testing found non-overlapping ranges; this is an authored variation choice, not proof of clinical distribution. The five scenarios remain anchored in qualitative source relationships only. Independent clinician review and suitable matched aggregate references remain necessary.

## Reproduction

`python -m unittest discover -s experiments/gate-a -p "test_adrenal*.py" -v`. All test cases and records are generated fictional fixtures in isolated disposable databases. Focused `/new-adrenal` route, `adult-adrenal-v15`, distinct from previous model contracts. Existing `mixed-practice/7` menu and family mapping remain unchanged. A future/new mixed protocol can include the adrenal family and assay with bounded measurement variation.
