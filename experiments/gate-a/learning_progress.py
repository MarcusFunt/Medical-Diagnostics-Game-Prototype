"""Read-only learner progress derived from already-authorized public projections."""
from __future__ import annotations

from collections import defaultdict
from typing import Mapping
import patient_state
import clinical_cases as clinical

SCHEMA="clinical-learning-progress/1"
HISTORICAL_NONCOMPARABLE={"adult-dyspnoea-rubric-v1","adult-acute-rubric-v2","adult-anaemia-composition-rubric/1"}
STATUS_KEYS={
    "diagnostic_accuracy":("correct","appropriate_uncertainty","partial","incorrect","not_assessed"),
    "evidence_binding":("supported","partial","insufficient","none_cited","not_assessed"),
    "test_selection":("core_released","incomplete","not_assessed"),
}


def empty_metrics():
    return {"completed":0,**{dimension:{status:0 for status in states} for dimension,states in STATUS_KEYS.items()}}


def _mapping(value):
    return value if isinstance(value,Mapping) else {}


def _record(metrics,debrief):
    metrics["completed"]+=1
    dims=_mapping(debrief.get("dimensions"))
    for dimension,allowed in STATUS_KEYS.items():
        status=_mapping(dims.get(dimension)).get("status")
        if (dimension!="diagnostic_accuracy" and type(debrief.get("rubric_version")) is str
                and debrief["rubric_version"] in HISTORICAL_NONCOMPARABLE
                or type(status) is not str or status not in allowed):
            status="not_assessed"
        metrics[dimension][status]+=1


def summarize(projections):
    """Count only completed, validated fictional clinical encounters.

    No patient text, case/encounter identifiers, hidden truth, or raw
    medical findings enter this aggregate. Blocked encounters are unknown,
    not mistakes or automatically counted as clinical completions.
    """
    totals=empty_metrics()
    family=defaultdict(empty_metrics)
    practice=defaultdict(empty_metrics)
    counts={"active_clinical":0,"restore_blocked":0,"engineering":0}
    seen=set()
    for projection in projections:
        target=projection.target_id
        if type(target) is not str or target in seen or target=="catalog":
            continue
        seen.add(target)
        if projection.status in {"forbidden","not_found"}:
            continue
        if projection.status=="restore_blocked":
            counts["restore_blocked"]+=1
            continue
        if projection.status not in {"active","encounter_complete"}:
            continue
        data=_mapping(projection.data)
        if not isinstance(data.get("clinical"),Mapping):
            counts["engineering"]+=1
            continue
        if projection.status=="active":
            counts["active_clinical"]+=1
            continue
        # The authority only projects debriefs after continuation validation.
        # Older/missing rubric dimensions remain unknown, not zero-success.
        presentation=_mapping(data["clinical"].get("presentation"))
        version=presentation.get("model_version")
        protocol=presentation.get("practice_version")
        if type(version) is not str or version not in patient_state.SUPPORTED_MODELS:
            version="unknown"
        if type(protocol) is not str or protocol not in clinical.PRACTICE_VERSIONS:
            protocol="focused"
        debrief=_mapping(data.get("debrief"))
        for metrics in (totals,family[version],practice[protocol]):
            _record(metrics,debrief)
    return {"schema":SCHEMA,"counts":counts,"overall":totals,
            "by_family":[{"id":key,**metrics} for key,metrics in sorted(family.items())],
            "by_practice":[{"id":key,**metrics} for key,metrics in sorted(practice.items())]}
