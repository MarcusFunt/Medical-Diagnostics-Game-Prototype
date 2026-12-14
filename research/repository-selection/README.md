# Medical diagnostics game repository selection

**Checkpoint:** Stages 0–2 complete; Stage 3 T0 source screening is complete for the three Stage 2-eligible candidates. An owner-authorized, software-only T1 probe of Synthea and Kitware Pulse is recorded in [12](12-t1-synthea-pulse-technical-run-2026-11-21.md). No clinically grounded route comparison or adoption decision has been made.

**Snapshot date:** 21 November 2026 (Europe/Copenhagen). This remains a selection record; candidate binaries and outputs were created only in disposable scratch environments.

## Authority and scope

- Earlier checkpoint instructions stopped after Stage 2 and then authorized Stage 3 T0. On 21 November, the owner explicitly authorized a bounded technical T1 run for Synthea and Pulse using Gate A as the candidate-independent behavior contract. Gate B clinical-case and reviewer approvals remain deferred and required before clinically grounded route comparison; other candidate execution remains unauthorized.
- [Repository selection plan v2.2](../source-inputs/medical_diagnostics_repository_selection_plan_2026-11-20_v2.2.md) is the process rubric: gates, evidence grades, inventory fields, role-based triage, and stage exit criteria. Later owner authorization supersedes the earlier stop only for the bounded run recorded in [12](12-t1-synthea-pulse-technical-run-2026-11-21.md).
- [Canonical repository inventory v1.1](../source-inputs/medical_diagnostics_game_canonical_repositories_and_research_2026-11-19_v1.1.md) is the source inventory and prior-research ledger. Its claims are not treated as fresh tests, legal clearance, or instructions to install or execute projects.
- [Source-input manifest](../source-inputs/MANIFEST.md) records snapshot provenance and SHA-256 hashes. The two repository-relative files are byte-for-byte frozen inputs; `.gitattributes` disables line-ending conversion for them so their hashes remain stable on Windows checkouts. Corrections belong in this checkpoint's working research records.

## Files

- [Requirements and provisional assumptions](00-requirements.md)
- [Normalized inventory](01-normalized-inventory.md)
- [Stage 2 shortlist and feasibility cards](02-stage2-triage.md)
- [Evidence, source pins, commands and safety boundary](03-evidence-and-reproducibility.md)
- [Experiment register](04-experiment-register.md)
- [Stage 3 T0 pre-execution screen](05-stage3-t0.md)
- [Owner-authorized Synthea/Pulse T1 technical run](12-t1-synthea-pulse-technical-run-2026-11-21.md)

## What was and was not done

Read-only inspection and the source-level T0 evidence are recorded in [05](05-stage3-t0.md). Under the later bounded authorization, exact-pin Synthea and Pulse source trees were cloned/copied to disposable scratch areas, dependencies installed, builds run, and the experiments in [12](12-t1-synthea-pulse-technical-run-2026-11-21.md) executed with synthetic data. No Gate A integration, clinical artifact validation, reference comparison, adoption decision, or release preparation occurred.

The bounded Synthea/Pulse technical probes are complete. The next decision is whether dynamic physiology remains necessary for the first slice. If it does, prepare a Gate B case/reference packet and obtain qualified-reviewer approval before a clinically grounded Pulse comparison. If it does not, keep Pulse deferred and resolve the static-history boundary without implying clinical validity. No candidate is approved for adoption or release by appearing in the comparison pool.

## Evidence notation

- **A-source:** local scope label for a pinned upstream path, source text, license file, or reuse seam inspected. It supports only the named source-level claim; it is not a separate v2.2 evidence grade and does not establish behavior or rights for all assets.
- **B, C, D:** retain the v2.2 meanings: upstream primary claim; secondary evidence; and inference/unresolved claim. Record source and date. D-grade effort and integration statements remain hypotheses until measured.
- **eligible:** eligible for the specifically named next-stage screen based on the recorded evidence. Stage 2 made three candidates eligible for T0 after review/approval; the completed T0 outcomes and review gate are in [05](05-stage3-t0.md). Eligibility does not authorize later execution without a separate owner instruction.
- **conditional:** the named future-scope requirement or blocker must be resolved before T0 eligibility.
- **shortlist:** membership in the Stage 2 comparison pool only; it conveys no eligibility, execution approval, adoption decision, or release readiness.
- **not-tested:** no relevant behavior was run. Source inspection and upstream claims do not change that status.

Earlier informal labels are normalized as follows: `viable to inspect only` becomes `eligible` for a named screen or `conditional` when a scope gate remains; `viable to test` is not used as a status. T0 completion alone does not authorize T1 or any later stage; the Synthea/Pulse probe has its own explicit authorization in [12](12-t1-synthea-pulse-technical-run-2026-11-21.md).

Each file keeps rights, privacy, integration, clinical validity, and evidence confidence separate. A public URL or MIT/Apache code grant does not clear bundled case text, datasets, recordings, models, dependencies, or generated outputs.

## Stage exit audit

| Stage | Desk exit evidence | Status and limits |
|---|---|---|
| **0 — Requirements and benchmark skeleton** | [Requirements card](00-requirements.md) records audience, learning objective, first-slice actions, platform, release modes, scope exclusions, quality/accessibility floor, effort model, intended-purpose assumption, and one compact fictional ECG case with a provisional hidden answer. | **Complete with assumptions pending approval.** The rhythm skeleton and vitals are illustrative and need clinical review before teaching use. |
| **1 — Inventory normalization** | [Inventory](01-normalized-inventory.md) contains 96 GitHub + 7 GitLab + 6 Hugging Face code/model + 2 dataset + 1 Orthanc Mercurial entries, with roles, relevance, provisional surface, rights/privacy flags, relationships, evidence grade/date and disposition. Supplemental references are separate. | **Desk normalization complete.** Non-shortlisted evidence remains the supplied 19 November audit; reuse surfaces can be inferred or explicitly unknown. |
| **2 — Triage and feasibility** | [Triage cards](02-stage2-triage.md) identify 11 repository capability candidates plus a custom-core comparator, two watchlist leads, and GH-11 as a ruled-out reference. Candidate cards include expected benefit, boundary, effort range, uncertainty, blockers, and a proposed falsifying experiment. | **Desk screen complete.** At Stage 2 exit, Open Sim Lab, GTAgentClinic, and GH-04 were eligible for T0 after checkpoint review/approval; current review and T0 results are in [05](05-stage3-t0.md). Other repository candidates remain conditional. Bounded technical evidence for Synthea and Pulse is in [12](12-t1-synthea-pulse-technical-run-2026-11-21.md); no foundation or portfolio is selected. |
| **3 — T0 pre-execution screen** | [T0 record](05-stage3-t0.md) records pinned source identity, inspected rights/resource caveats, package hooks, network and data surfaces, uncertainties, outcomes, and bounded role-specific T1 contracts for the three Stage 2-eligible candidates. | **Source screen complete for GH-45, GH-54, and GH-04.** Their T0 records remain source-only. Conditional candidates were not screened. Subsequent Synthea/Pulse execution is separately bounded in [12](12-t1-synthea-pulse-technical-run-2026-11-21.md). |
| **T1 — technical capability probes** | [Combined run](12-t1-synthea-pulse-technical-run-2026-11-21.md) records exact pins, toolchains, synthetic fixtures, commands, hashes, Synthea build/tests, Pulse build/runtime output, warnings, and boundaries. | **Complete within the software-only scope.** No Gate A integration or clinical comparison was run; Gate B remains required before clinically grounded comparison. |

**Not established:** production installation safety, exhaustive runtime/network behavior, complete dependency or resource rights clearance, clinical accuracy or validity, learning outcomes, accessibility behavior, deployment cost, or adoption/release readiness. No T2 or later stage has begun.
