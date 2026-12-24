# Focused review of unresolved fictional case assessments

**24 December 2026, overnight branch** — developer validation only. No real
patient data or medical advice. The exact case models and rubric versions
are preserved. This review identifies gaps in what can be learned from the
simulated observations; it does not assert clinical diagnoses or propose
clinical ordering schedules.

## Method

The optional reproduction audit matches the earlier 157-case aggregate
exactly. 47 versioned encounters had one or more unsupported reference
labels after the standardized interview and all offered initial investigations;
13 had no supported modeled conclusion. Seven distinct family/seed pairs
account for those 13 versioned encounters. Each of the 13 was reproduced
using fresh disposable authority databases and the same public commands.
All reference and evidence outcomes matched the earlier audit. A separate
seven-case software exercise repeated the relevant chemistry or renal
function panel after 2 h and 5 h of simulated time, then released results
within the authored six-hour interval. First blood collection is 5 min
following the order; repeat times are relative to the simulated clock.
All observations below are **fictional generated values**, not patient data.

## Significant findings

### 1. Metabolic v6: early volume-depletion pattern (seeds 0 and 6)

- Both cases show the modeled fluid-history/exam clue (dry mucosa); initial
  creatinine is 84.1 and 86.6 µmol/L respectively. The authored rubric
  requires raised creatinine as well as that history/exam clue. Both are
  initially insufficient. Seed 0 blood pressure 115/66; seed 6 109/70.
- Repeated chemistry at the same simulated times distinguishes their later
  evidence: seed 0 stays insufficient (84.1 → 86.0 → 88.8 µmol/L); seed 6
  becomes supported (86.6 → 88.5 → 91.3 µmol/L). Measured practice /2
  seed 0 gives 82.6 → 83.8 → 89.9, also insufficient. This demonstrates
  sensitivity to trajectory and measurement, not an actual diagnostic cut-off.
- Interpretation: a single absolute creatinine criterion can miss the
  modeled early change. Do not fix by lowering the threshold until every
  reference is predictable. Consider future versioned broad uncertainty
  feedback and time-resolved evidence with source-context validation. The
  older rubric remains pinned. Literature does not justify treating dryness
  or urine concentration alone as definitive; a prospective study of 130
  older adults found physical signs poorly sensitive ([Fortes et al.,
  PMID 25444573](https://pubmed.ncbi.nlm.nih.gov/25444573/)). That cohort
  is older than many fictional profiles and is not direct calibration data.
  A controlled 18-volunteer study demonstrated meaningful between-person
  and within-person variation in hydration markers ([Cheuvront et al.,
  PMID 20631205](https://pubmed.ncbi.nlm.nih.gov/20631205/)). Creatinine
  kinetics following altered filtration are time dependent in the modeled
  study by [Waikar and Bonventre, PMID 19244578](https://pubmed.ncbi.nlm.nih.gov/19244578/).

### 2. Renal v10: overlapping evidence (seed 0)

- Initial creatinine 87.3 µmol/L; dry mucosa, no prior creatinine available,
  no compatible positive fluid history after targeted interview. Both
  focused and measured practice /3 initially have insufficient support.
- Focused serial creatinine 87.3 → 89.9 → 93.2; measured /3 86.8 → 90.7
  → 92.5. Both now provide compatible broad renal and sediment-based
  tubular clues, but the modeled volume-related contributor remains
  unsupported because compatible fluid history is absent. Broad renal
  uncertainty is now available and rewarded by the existing rubric. The
  sediment pathway may be supported even though the latent reference is
  different; observed evidence and hidden causes are not interchangeable.
- Preserve this deliberate overlap. Candidate improvement: make the
  follow-up feedback explain why broad renal concern is warranted while
  the specific volume-related cause is not established. Do not create a
  missing chart sample or fabricate a positive history to help the learner.
  Longitudinal measurement, collection provenance and true-to-observation
  feedback are useful engineering targets. The kinetics study above is
  support for timing awareness, not calibration of this six-hour scenario.

### 3. Respiratory v8: asthma-pattern ambiguity (seeds 4 and 22)

- Seed 4 has reported prior episodes of wheezing/tightness but no diffuse
  wheeze during the examination. Seed 22 has diffuse expiratory wheeze,
  but no reported prior episodes. Initial gas exchange, written chest
  radiograph and other limited tests offer no alternate asthma-specific
  evidence pathway. This persists across measured and ideal variants.
- Mixed judgment /6 seed 22 correctly allows justified deferral after
  complete cited assessment, unlike the older formats. This is a useful
  example of uncertainty, not a grader bug: wheeze history and current
  findings are imperfect clues.
- Future versioned investigation: objective spirometry/flow variability
  with explicit quality and time context. A study of 500 asthma clinic
  subjects found symptoms/history did not predict measured spirometry
  ([Cowie, Underwood and Field, PMID 17885693](https://pubmed.ncbi.nlm.nih.gov/17885693/)).
  A prospective primary-care airway obstruction cohort found office
  spirometry contributed more to diagnostic confidence than history or
  examination alone ([PMID 22094827](https://pubmed.ncbi.nlm.nih.gov/22094827/)).
  A cross-sectional population study found limited agreement of a single
  spirometry measurement with its study-defined asthma classification
  ([PMID 29211208](https://pubmed.ncbi.nlm.nih.gov/29211208/)). A future
  simulated flow test must remain imperfect and must not automatically
  establish the hidden diagnosis. Current ABG describes modeled severity,
  not etiology. No spirometry or treatment response added by this review.

### 4. Cardiac v11 and cardiorenal v13: filling impairment without overt congestion

- V11 seed 4: BNP 128.7 pg/mL, EF 65%, no clear written filling abnormality,
  no modeled crackles, oedema or radiographic congestion. Both authored
  filling-impairment support requirements absent. V13 seed 1: BNP 168.3,
  EF 57%, positive written filling clue and compatible dyspnoea history,
  but no modeled overt congestion. Prior creatinine 87.6 µmol/L, first
  current 98.2, repeat 98.6 and 99.1; no sufficient change in the current
  fictional renal pathway. No supported modeled conclusion in either.
- These are intentionally difficult cases where a low-dimensional resting
  model does not expose all causal evidence. Do not make BNP alone establish
  heart failure or let coincident cardiac/renal findings prove direction.
- A small primary exercise-hemodynamic study in patients with dyspnoea,
  preserved EF and normal resting findings identified abnormalities during
  exercise despite unrevealing resting data ([Borlaug et al., PMID 20543134](https://pubmed.ncbi.nlm.nih.gov/20543134/)).
  Simultaneous invasive and non-invasive exercise assessment also raised
  concerns about relying solely on resting echo to exclude filling-pressure
  disease ([Obokata et al., PMID 28039229](https://pubmed.ncbi.nlm.nih.gov/28039229/)).
  This supports future research into an independently justified dynamic
  hemodynamic observation; it is not evidence that these exact fictional
  values diagnose HFpEF. The game has an authored resting proxy only and
  no validated exertion model, invasive pressures or causal clinical test.

## Serial test result summary

| Protocol/seed | Creatinine sequence (µmol/L, fictional) | Specific reference support after serial tests | Other modeled support |
|---|---|---|---|
| v13 /1 | 98.2, 98.6, 99.1 | Insufficient | None |
| v6 /0 | 84.1, 86.0, 88.8 | Insufficient | None |
| v6 /6 | 86.6, 88.5, 91.3 | Supported | Volume contributor |
| v10 /0 | 87.3, 89.9, 93.2 | Insufficient | Broad renal and sediment-based tubular clues |
| practice /1 seed 0 | 84.1, 86.0, 88.8 | Insufficient | None |
| practice /2 seed 0 | 82.6, 83.8, 89.9 | Insufficient | None |
| practice /3 seed 0 | 86.8, 90.7, 92.5 | Insufficient | Broad renal and sediment-based tubular clues |

Three of seven gained at least one supported modeled conclusion, only one
of seven gained full specific reference support. All seven exact-feedback
and authority invariants passed. Repeated latent seeds are not independent
clinical observations. Selected sample numbers are not a calibration set.

## Prioritized next engineering tasks

1. Keep judgment deferral and broad uncertainty explicit; expose them in
   newly versioned focused routes when appropriate, not older saved cases.
2. Evaluate objective, imperfect flow/serial test capabilities with source
   data and physiological consistency instead of changing arbitrary grading
   thresholds. Consider whether each additional observation answers a
   different question than already modeled measurements.
3. Add quantitative, context-matched reference checks before changing
   distributions. Investigate intentional constant oxygenation and blood
   pressure separately from the latent cause. All future case identities
   and acquisition methods remain versioned.
4. Independent medical/educational review. No clinical diagnosis, grading
   threshold, treatment, or model calibration is validated by these results.

Local reproducibility artifacts (not committed):
`.local/overnight-ambiguity-review/review-details.json` and
`serial-details.json` are developer-only synthetic observations generated
in disposable databases. The exact scripts `review_queue.py` and
`review_serial.py` remain in the same directory. No real records or
production data were read or modified.
