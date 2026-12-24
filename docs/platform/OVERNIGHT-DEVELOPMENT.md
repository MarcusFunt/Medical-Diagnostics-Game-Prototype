# Overnight development — 24 December 2026

Worktree: D:\projects\Medical-Diagnostics-Game-Overnight-20261224
Branch: pip/overnight-20261224. Original main and its six dirty files preserved.
No production service, normal save database, credentials, or remote branch changed.

## Checkpoint 0

`ebb052c`: exact copy of the six local grounding/acute-rubric/registry fixes over 851e36e.
Pinned native environment: Gate A 233 tests, 2 optional WFDB skips, no failures or expected failures; platform 26 passes.

## Checkpoint 1: evidence-specific anaemia debrief

New adult-anaemia-composition-rubric/2 for newly submitted v4 encounters (unmarked historical submissions replay under /1).
- Missing evidence refers to the submitted diagnoses, not the hidden reference diagnosis.
- Grading derives relevant roles from visible, finite, unit-checked lab measurements and the positive authored history statement.
- Separate minimal investigation workup checks: CBC, appropriate iron study/ferritin, CRP if inflammation, and additional receptor test in the bounded mixed/indeterminate-ferritin teaching pathway.
- Full workup is not equivalent to sufficient cited evidence. These are illustrative rubric pathways, not real clinical requirements.
- Red-first five tests: four failures on prior rubric; legacy recovery passed. All five green after implementation.
- Full Gate A 238 tests, 2 optional skips, platform Python 26 and contract JS 58 passed. Player Python 18 and Node 42 passed. Generated contract check passed. No live model or browser rerun in this checkpoint.

## Next milestone: varied anaemia cases without changing v4

A separate v5 model is being explored, with independent deterministic severity/baseline draws, overlapping iron and inflammation markers, variable patient history, and bounded anaemic phenotypes. Preserve v1–v4 model behavior and request replay. Current tests specify deterministic generation, CBC/iron-panel consistency, imperfect marker separation, data capture/recovery, and appropriate uncertainty. Tests failed against the pre-v5 code as expected. Add explicit new-generation route rather than change an existing replay-sensitive action. This is a pedagogical distribution, not a population prediction or estimate of diagnostic accuracy.

Qualitative sources for the planned variation:
- Skikne et al., prospective multicenter study (2011), PMID 21812017, https://pubmed.ncbi.nlm.nih.gov/21812017/ — receptor measurements discriminate imperfectly; combining markers improved detection in the study, not a validation of our thresholds.
- PMID 38224988, tertiary rheumatology cohort, https://pubmed.ncbi.nlm.nih.gov/38224988/ — reported variation and association between receptor and inflammatory markers. Search abstract reviewed; direct page returned a CAPTCHA, not bypassed.
- PMID 16435056, microcytic anaemia series, https://pubmed.ncbi.nlm.nih.gov/16435056/ — groups had broad overlapping receptor concentrations; selection and assay limit generalization. Search abstract reviewed; direct page returned CAPTCHA.
- Existing qualitative mechanism references in PATHOLOGY-COMPOSITION.md. No coefficient or draw range is fitted to any of these studies.
