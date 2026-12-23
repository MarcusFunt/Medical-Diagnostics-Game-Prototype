# Validation and source register

## Evidence levels

Record software verification, physiological consistency, clinical plausibility and educational validity separately. A passing schema or checksum establishes none of the last three by itself. Assign a validation status to each capability and intended population. Preserve supporting sources and known exclusions.

The existing Pulse validation records are engineering evidence for the pinned configurations. They do not establish clinical diagnostic separability or validate a mapping to the adult case model. The project comparison found overlap between selected pneumonia and ARDS outputs at equal severity. See the [historical comparison](../../../research/platform-components/2026-12-21-pulse-consistency-v1.md) and [Pulse decision](../ADR-007-pulse-condition-investigations.md).

## Stage 1 acceptance specification

| Check | Expected outcome | Evidence needed |
| --- | --- | --- |
| Catalog structure | Unique identifiers, valid owners, resolvable inputs, explicit units | Static catalog check |
| Ownership | Competing owners or missing required inputs rejected | Existing registry tests and later mapping tests |
| Time | Collection and release remain bound to the correct state | Lifecycle and equal-time tests |
| Reopening | Same stored acquisition and evidence survive recovery | Recovery, corruption and version tests |
| Repetition | Reopening is identical, a new specimen follows the declared variation model | Deterministic replay and new-acquisition tests |
| Cross-model consistency | Shared quantities agree within method-specific tolerances | Configured mapping tests with justified tolerances |
| Uncertainty | Unknown, negative, unavailable and pending remain distinct | Projection and assessment tests |
| Patient knowledge | Repeated and multi-part questions respect recall and disclosure | Grounded dialogue tests and failure injection |
| Clinical plausibility | Findings and combinations fit the declared population and context | Source comparison and later clinical review |
| Educational validity | Evidence supports the intended conclusion and alternatives receive fair credit | Blinded reasoning review and rubric tests |

The last six checks require implementation or evidence beyond this design packet. The catalog check verifies structural consistency only. Record a separate result for each future test and each provider configuration.

## Calibration and data use

Use independent patients or cohorts for evaluation when fitting a model to data. Examine measurement timing, units, specimen identity, selection bias, missingness and relevant comorbidity. A chart diagnosis can reflect a provisional assessment or later knowledge. Do not equate it with simulated ground truth without review.

The MIMIC-IV demo is a limited public sample of 100 patients and omits free-text clinical notes. Its chart and storage times have source-specific meanings. The full database requires credentialed access. Verify applicable permissions before using or distributing derived material. The existing importer remains offline research infrastructure.

For numerical variation, distinguish between-person variation, change within a person and measurement error. Fit or bound each component from appropriate evidence. Preserve a deterministic acquisition identity. A reference interval and an engineering guard range have different purposes.

## Sources and their use

Source review date 23 December 2026. Documentation describes upstream behavior at the time reviewed. It does not certify the project's pinned build.

| ID | Source | Use and limits |
| --- | --- | --- |
| S1 | [FHIR R4 Observation](https://hl7.org/fhir/R4/observation.html), [DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html), [Specimen](https://hl7.org/fhir/R4/specimen.html) | Observation, report and collection semantics. The local schema is not claimed to be FHIR compliant. |
| S2 | [FHIR R4 Condition](https://hl7.org/fhir/R4/condition.html), [Provenance](https://hl7.org/fhir/R4/provenance.html) | Distinguish clinical status, verification and source lineage. Simulation truth remains a separate concept. |
| S3 | [LOINC structure](https://loinc.org/kb/faq/structure), [718-7](https://loinc.org/718-7), [UCUM](https://ucum.org/ucum) | Identify measured properties and units. Mapping requires specimen and method review. The v1 unit allowlist lacks `ug/L`. |
| S4 | [Pulse scenario documentation](https://pulse.kitware.com/_scenario_file.html), [FAQ](https://pulse.kitware.com/_f_a_q.html), [respiratory methodology](https://pulse.kitware.com/_respiratory_methodology.html) | State, data requests and condition-specific evaluation. Each pinned mapping needs its own verification. |
| S5 | [Synthea Generic Module Framework](https://github.com/synthetichealth/synthea/wiki/Generic-Module-Framework) | Reference for state transitions and modular histories. It does not establish a validated interactive physiology model. |
| S6 | [BSG iron deficiency guideline](https://pmc.ncbi.nlm.nih.gov/articles/PMC8515119/), [WHO ferritin guideline](https://www.who.int/publications/i/item/9789240000124) | Ferritin and inflammation influence interpretation. The BSG full text was inaccessible during direct retrieval, so the indexed passage and WHO guidance were used for this design. Neither validates numeric coefficients. |
| S7 | [NICE pneumonia guidance](https://www.nice.org.uk/guidance/NG250/chapter/recommendations), [epilepsy guidance](https://www.nice.org.uk/guidance/ng217/chapter/diagnosis-and-assessment-of-epilepsy), [depression guidance](https://www.nice.org.uk/guidance/ng222/chapter/Recommendations) | Examples of context-dependent assessment and limitations of individual findings. Direct page retrieval failed, so use indexed recommendations pending full review for a clinical release. |
| S8 | [MIMIC-IV demo 2.2](https://www.physionet.org/content/mimic-iv-demo/2.2/), [MIMIC laboratory documentation](https://mimic.mit.edu/docs/iv/modules/hosp/labevents.html) | Offline observational analysis. Specimen, chart and storage fields require careful interpretation. The demo has limited coverage. |
| S9 | [NIST measurement uncertainty definitions](https://physics.nist.gov/cuu/Uncertainty/basic.html) | Measurement models may include contributions from samples, observers and instruments. No numerical distribution is adopted here. |
| S10 | [FDA patient-focused glossary](https://www.fda.gov/drugs/development-approval-process-drugs/patient-focused-drug-development-glossary) | Distinguishes patient-reported outcomes from other assessments. Patient recollection is represented separately in the proposed model. |

The source register establishes design provenance. It does not confer rights to redistribute source data or establish clinical validation.
