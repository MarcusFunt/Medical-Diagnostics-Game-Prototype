"""Generate/check the developer-only fictional clinical capability matrix.

No patient values, accounts, databases, external requests or model inference.
The registry is authoritative; the matrix describes availability, not medical validity.
"""
from pathlib import Path
import argparse
import re
import sys

ROOT = Path(__file__).resolve().parents[2] if Path(__file__).parent.name == "gate-a" else Path.cwd()
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "experiments/gate-a"))

import clinical_cases as clinical
import clinical_generation as generation
import clinical_laboratory as lab
import patient_state as patient

MATRIX = ROOT / "docs/platform/CASE-CAPABILITY-MATRIX.md"


def _cell(values):
    return "<br>".join(values) or "None"


def _yes(enabled):
    return "Yes" if enabled else "No"


def _version_order(version):
    match = re.search(r"-v(\d+)$|/(\d+)$", version)
    return (int(next(g for g in match.groups() if g is not None)) if match else 0, version)


def _route(version, field):
    if field == "model_version" and version in patient.RETIRED_MODELS:
        return "Retired: generation and restoration unsupported"
    candidates = [r.id for r in generation.ROUTES.values() if getattr(r, field) == version]
    if field == "model_version" and version == patient.MULTIMODAL_MODEL:
        candidates.extend(r.id for r in generation.ROUTES.values() if r.model_version is None and r.practice_version is None)
    return _cell(f"`{name}`" for name in sorted(candidates))


def render():
    lines = [
        "# Current fictional case capability matrix",
        "",
        "Generated from the immutable case-capability and generation registries. "
        "This describes implemented software availability, **not clinical diagnostic validity**. "
        "Older versions are retained for consistency and replay; new capabilities remain version-scoped.",
        "",
        "Reproduce with `python experiments/gate-a/clinical_capability_matrix.py --check` "
        "from the repository root; use `--write` after a deliberate capability change.",
        "",
        "Retired whole-body version adult-whole-body-v16 cannot be generated or restored. "
        "The separate thyroid v16 contract remains supported.",
        "",
        "## Focused model contracts",
        "",
        "| Model | Generation route | Offered investigations (IDs) | Managed panels | Offered exams | Synthetic ECG waveform |",
        "|---|---|---|---|---|---|",
    ]
    for version in sorted(patient.CASE_CAPABILITIES, key=_version_order):
        cap = patient.CASE_CAPABILITIES[version]
        route = _route(version, "model_version")
        if route == "None":
            route = "No explicit generation route (legacy/API contract)"
        lines.append("| " + " | ".join((
            version, route, _cell(cap.investigations), _cell(sorted(cap.managed_panels)),
            _cell(cap.examinations), _yes(cap.waveform_ecg),
        )) + " |")
    lines += [
        "",
        "Managed panels have versioned patient-state captures. Other offered items may be bounded authored "
        "written reports, historical records, legacy observations or supported artifacts. "
        "Echo measurements are written reports, not image frames. Synthetic ECG capability is not validated diagnostic ECG. "
        "Investigations outside the underlying family scope do not become fabricated normal results.",
        "",
        "## Practice protocols",
        "",
        "| Protocol | Families | Explicit route | Fictional measurement variation | Shared menu (investigations/exams) | Evidence-bound deferral |",
        "|---|---:|---|---|---|---|",
    ]
    for v in sorted(clinical.PRACTICE_VERSIONS, key=lambda x: (not x.startswith("mixed-practice/"), _version_order(x))):
        shared = clinical.shared_practice_menu({"practice_version": v})
        menu = (f"{len(clinical.shared_practice_investigations({'practice_version':v}))}/"
                f"{len(clinical.shared_practice_examinations({'practice_version':v}))}" if shared else "No")
        lines.append("| " + " | ".join((
            v, str(len(clinical.practice_families(v))), _route(v, "practice_version"),
            _yes(v in lab.VARIATION_PRACTICE_VERSIONS), menu, _yes(v in clinical.DEFERRAL_PRACTICE_VERSIONS),
        )) + " |")
    lines += [
        "",
        "Mixed practice hides its selected family until feedback. Shared-menu versions reduce initial menu clues, "
        "but clinical presentation and later out-of-scope responses remain observable. Focused judgment versions "
        "explicitly disclose the broad family. Measurement variation applies to supported managed measurements only. "
        "Deferral is a sole conclusion and requires evidence-bound workup without a supported modeled conclusion; "
        "it is not a real clinical decision rule.",
        "",
        "## Verification and limitations",
        "",
        "| Area | Representative automated evidence | Outstanding gap |",
        "|---|---|---|",
        "| Clinical mechanisms and combined pathologies | Versioned pathway and population tests; adrenal, thyroid and nutrition authority tests | Clinical calibration and independent evaluation of assumptions |",
        "| Version compatibility and availability | `test_case_capabilities`, `test_clinical_generation`, `test_focused_judgment`, `test_thirteen_family_practice` | Add new versions rather than mutate old case definitions |",
        "| Evidence and grading | `test_clinical_rubric_audit`, `test_measurement_uncertainty`, `test_focused_judgment` and family-specific evidence tests | Evidence sufficiency remains authored |",
        "| Timing and provenance | `test_clinical_collection_projection`, `measurement-history.test.mjs`, cancellation and evidence annotation browser tests | More source-supported serial and dynamic observations |",
        "| Recovery and ownership | `test_interview_transactions`, `test_batched_projection`, `test_recovery_hardening`, browser client/draft/submission and projection checks | Manual cross-device and interrupted network validation |",
        "| Native engineering physiology and artifact viewer | Existing Pulse/provider/waveform/volume/cine tests and synthetic native browser workflow | Real-world diagnostic capabilities and independent validation |",
        "| Developer audit and learning progress | Population, aggregate comparison, rubric and progress tests | Educational outcomes are not a competence score |",
        "",
        "Version and replay fingerprints, acquisition consistency, synthetic population and rubric audits, "
        "cross-language public projection checks, and browser workflows are tracked in the "
        "[Christmas development log](CHRISTMAS-DEVELOPMENT.md) and [overnight implementation log](OVERNIGHT-DEVELOPMENT.md). "
        "The native Pulse/PME engineering path remains distinct from the fictional case models. "
        "Clinical calibration, independent human review, real-world diagnostic validity, and manual cross-device "
        "verification remain outstanding. No patient data are imported by this generator.",
        "",
    ]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--write", action="store_true")
    args = parser.parse_args()
    expected = render()
    if args.check:
        if MATRIX.read_text(encoding="utf-8") != expected:
            parser.exit(1, "Capability matrix differs from the registry; regenerate with --write.\n")
        print("Fictional capability matrix matches the registry.")
    else:
        MATRIX.write_text(expected, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
